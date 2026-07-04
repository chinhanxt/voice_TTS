// State management
let appState = 'idle'; // idle, listening, processing, speaking
let mediaRecorder = null;
let audioChunks = [];
let silenceTimer = null;
let silenceThreshold = 0.015; // Noise threshold (adjustable)
let speakStartTime = 0;
let lastSoundTime = 0;
let isHandsFree = false;

// Concierge (Foreground/Background Agent) State
let currentFillerAudio = null;
let currentReplyAudio = null;
let playReplyWhenReady = false;
let isReplyReady = false;
let activeBubbleParagraph = null;
const cachedFillerUrls = new Map();
let isPrecaching = false;

// Audio Queue variables for streaming
let audioQueue = [];
let isPlayingQueue = false;
let playQueueWhenReady = false;
let currentFullReplyText = "";

const FILLERS = [
    {
        id: 'giai_the',
        keywords: ['giải thể', 'doanh nghiệp', 'mẫu đơn', 'pháp lý', 'đơn'],
        text: 'Dạ em nghe đây ạ, câu hỏi về thủ tục giải thể doanh nghiệp để em kiểm tra kho dữ liệu pháp lý cho anh nhé...'
    },
    {
        id: 'vocal_bridge',
        keywords: ['vocal bridge', 'sdk', 'api', 'thư viện', 'phát triển'],
        text: 'Dạ em nhận được câu hỏi về bộ công cụ phát triển Vocal Bridge SDK rồi ạ, để em tra cứu tài liệu kỹ thuật cho anh nhé...'
    },
    {
        id: 'concierge',
        keywords: ['concierge', 'foreground', 'background', 'kiến trúc'],
        text: 'Dạ câu hỏi về kiến trúc Concierge giảm độ trễ đúng không ạ, anh chờ em tra cứu tài liệu bài học nhé...'
    },
    {
        id: 'latency',
        keywords: ['độ trễ', 'latency', 'chậm', 'lâu'],
        text: 'Dạ về vấnới tối ưu độ trễ trong ứng dụng giọng nói, để em kiểm tra tài liệu thiết kế hệ thống nhé...'
    },
    {
        id: 'call',
        keywords: ['gọi điện', 'phone', 'telephony', 'cuộc gọi'],
        text: 'Dạ em đã nhận được câu hỏi về tích hợp cuộc gọi điện thoại rồi, anh đợi em tìm hướng dẫn phần này nhé...'
    },
    {
        id: 'eval',
        keywords: ['eval', 'đánh giá', 'kiểm thử', 'test'],
        text: 'Dạ về phương pháp đánh giá chất lượng hội thoại bằng AI, để em tra cứu tài liệu kiểm thử cho anh nhé...'
    },
    {
        id: 'game',
        keywords: ['tic-tac-toe', 'game', 'trò chơi', 'caro'],
        text: 'Dạ cách xây dựng trò chơi cờ caro bằng giọng nói đúng không ạ, đợi em mở tài liệu hướng dẫn code nhé...'
    },
    {
        id: 'default',
        keywords: [],
        text: 'Dạ em đã nhận được câu hỏi của anh rồi, anh chờ em kiểm tra tài liệu kiến thức một chút nhé...'
    }
];

// Dynamic Noise Floor Calibration variables
let noiseSamples = [];
let isCalibrated = false;
let calibrationStartTime = 0;
const CALIBRATION_DURATION = 400; // ms to listen to the room's noise before setting threshold


// Audio context & nodes for visualization
let audioCtx = null;
let analyser = null;
let micStream = null;
let sourceNode = null; // Mic source
let activeAudio = null; // HTML5 audio element for TTS playback
let activeAudioSource = null; // Audio node for TTS visualizer

// History for conversation
let chatHistory = [];

// Canvas setup
const canvas = document.getElementById('visualizer-canvas');
const ctx = canvas.getContext('2d');

// DOM Elements
const micTrigger = document.getElementById('mic-trigger');
const agentStateText = document.getElementById('agent-state-text');
const speechPreviewText = document.getElementById('speech-preview-text');
const voiceSelect = document.getElementById('voice-select');
const handsfreeToggle = document.getElementById('handsfree-toggle');
const chatMessages = document.getElementById('chat-messages');
const clearChatBtn = document.getElementById('clear-chat');

// Initial setup
window.addEventListener('DOMContentLoaded', () => {
    resizeCanvas();
    window.addEventListener('resize', resizeCanvas);
    
    // Check connection health
    checkHealth();
    
    // Fetch available voices
    fetchVoices();
    
    // Event listeners
    micTrigger.addEventListener('click', toggleInteraction);
    handsfreeToggle.addEventListener('change', (e) => {
        isHandsFree = e.target.checked;
        if (!isHandsFree && appState === 'listening') {
            stopListening(true); // stop and cancel VAD
        }
    });
    
    clearChatBtn.addEventListener('click', clearChat);
    
    // Bind quick questions
    document.querySelectorAll('.quick-ask-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const question = btn.getAttribute('data-question');
            addChatMessage('user', question);
            startConciergeFlow(question);
        });
    });

    // Re-precache filler audios when voice is changed
    voiceSelect.addEventListener('change', () => {
        precacheFillers();
    });
    
    // Start visualization loop
    requestAnimationFrame(renderVisualizer);
});

function resizeCanvas() {
    canvas.width = canvas.parentElement.clientWidth;
    canvas.height = canvas.parentElement.clientHeight;
}

// Toast notification helper
function showToast(message, type = 'error') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
        <span>${message}</span>
        <span class="toast-close">&times;</span>
    `;
    container.appendChild(toast);
    
    toast.querySelector('.toast-close').addEventListener('click', () => {
        toast.remove();
    });
    
    setTimeout(() => {
        toast.remove();
    }, 6000);
}

// API Helpers
async function checkHealth() {
    try {
        const response = await fetch('/health');
        if (!response.ok) throw new Error("Offline");
        
        const health = await response.json();
        
        // Update connection status lights
        updateStatusLight('status-stt', health.stt_loaded);
        updateStatusLight('status-llm', health.ollama_connected);
        updateStatusLight('status-tts', health.vieneu_connected);
        
        if (!health.ollama_connected) {
            showToast("Không tìm thấy Ollama hoặc Gemma 2. Vui lòng đảm bảo Ollama đang hoạt động và đã tải mô hình gemma2:2b.", "error");
        }
        if (!health.vieneu_connected) {
            showToast("Hệ thống phát âm VieNeu-TTS chưa được bật. Phản hồi sẽ không có giọng phát âm.", "error");
        }
    } catch (e) {
        updateStatusLight('status-stt', false);
        updateStatusLight('status-llm', false);
        updateStatusLight('status-tts', false);
        showToast("Không thể kết nối đến máy chủ Voice Agent của bạn.", "error");
    }
}

function updateStatusLight(elementId, isOnline) {
    const el = document.getElementById(elementId);
    if (isOnline) {
        el.className = 'status-indicator online';
    } else {
        el.className = 'status-indicator offline';
    }
}

async function fetchVoices() {
    try {
        const response = await fetch('/api/voices');
        const data = await response.json();
        
        voiceSelect.innerHTML = '';
        data.voices.forEach(voice => {
            const option = document.createElement('option');
            option.value = voice.id;
            option.textContent = voice.name;
            if (voice.id === 'Bình An') option.selected = true;
            voiceSelect.appendChild(option);
        });
        
        // Start precaching fillers for the selected voice
        precacheFillers();
    } catch (e) {
        showToast("Lỗi khi tải danh sách giọng nói. Sử dụng giọng mặc định.");
    }
}

// State transition helper
function setAppState(state) {
    appState = state;
    micTrigger.className = state;
    
    switch (state) {
        case 'idle':
            agentStateText.textContent = isHandsFree ? 'Đang đợi kích hoạt rảnh tay...' : 'Nhấn để bắt đầu nói';
            speechPreviewText.textContent = '';
            break;
        case 'listening':
            agentStateText.textContent = 'Đang nghe...';
            speechPreviewText.textContent = 'Hãy nói gì đó...';
            break;
        case 'processing':
            agentStateText.textContent = 'Đang suy nghĩ...';
            break;
        case 'speaking':
            agentStateText.textContent = 'Đang trả lời...';
            break;
    }
}

// Start capturing microphone
async function startListening() {
    if (activeAudio) {
        activeAudio.pause();
    }
    
    audioChunks = [];
    
    try {
        if (!audioCtx) {
            audioCtx = new (window.AudioContext || window.webkitAudioContext)();
        }
        
        micStream = await navigator.mediaDevices.getUserMedia({ 
            audio: {
                echoCancellation: true,
                noiseSuppression: true,
                autoGainControl: true
            } 
        });
        
        // Setup analyser
        analyser = audioCtx.createAnalyser();
        analyser.fftSize = 256;
        sourceNode = audioCtx.createMediaStreamSource(micStream);
        sourceNode.connect(analyser);
        
        // Setup MediaRecorder
        mediaRecorder = new MediaRecorder(micStream);
        mediaRecorder.ondataavailable = (event) => {
            if (event.data.size > 0) {
                audioChunks.push(event.data);
            }
        };
        
        mediaRecorder.onstop = processRecording;
        
        // Start recording
        mediaRecorder.start(100);
        setAppState('listening');
        
        // Voice Activity Detection / Silence Detection (VAD)
        lastSoundTime = Date.now();
        speakStartTime = Date.now();
        
        // Reset dynamic noise calibration
        noiseSamples = [];
        isCalibrated = false;
        calibrationStartTime = Date.now();
        
        monitorMicLevel();
        
    } catch (err) {
        console.error(err);
        showToast("Không thể truy cập microphone. Vui lòng cấp quyền truy cập.", "error");
        setAppState('idle');
    }
}

function monitorMicLevel() {
    if (appState !== 'listening') return;
    
    const bufferLength = analyser.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);
    analyser.getByteFrequencyData(dataArray);
    
    // Calculate RMS/Average volume excluding the first 2 low-frequency bins to suppress AC hum / fan noise
    let sum = 0;
    const ignoreLowBins = 2;
    for (let i = ignoreLowBins; i < bufferLength; i++) {
        sum += dataArray[i];
    }
    const average = sum / (bufferLength - ignoreLowBins) / 255.0; // scale 0.0 - 1.0
    
    const now = Date.now();
    
    // Perform dynamic noise floor calibration during the calibration window
    if (!isCalibrated) {
        if (now - calibrationStartTime < CALIBRATION_DURATION) {
            noiseSamples.push(average);
        } else {
            const avgNoise = noiseSamples.length > 0 ? (noiseSamples.reduce((a, b) => a + b, 0) / noiseSamples.length) : 0.015;
            // Set threshold to 1.45x noise floor, bounded between 0.015 and 0.08
            silenceThreshold = Math.min(0.08, Math.max(0.015, avgNoise * 1.45 + 0.005));
            isCalibrated = true;
            logger(`Hiệu chỉnh tạp âm hoàn tất. Ngưỡng tiếng ồn động: ${silenceThreshold.toFixed(4)} (nền: ${avgNoise.toFixed(4)})`);
        }
    }
    
    // If volume is above threshold, reset silence timer
    if (average > silenceThreshold) {
        lastSoundTime = now;
        if (now - speakStartTime > 500) {
            speechPreviewText.textContent = "Hệ thống đang thu âm giọng của bạn...";
        }
    }
    
    // Silence detection: If silence lasts longer than 0.8s after user has started speaking
    if (now - lastSoundTime > 800 && now - speakStartTime > 800) {
        logger("Phát hiện khoảng lặng, tự động dừng thu âm...");
        stopListening(false); // stop naturally
        return;
    }
    
    requestAnimationFrame(monitorMicLevel);
}

function stopListening(cancel = false) {
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
        if (cancel) {
            mediaRecorder.onstop = null; // discard
        }
        mediaRecorder.stop();
    }
    
    if (micStream) {
        micStream.getTracks().forEach(track => track.stop());
    }
    
    if (cancel) {
        setAppState('idle');
    } else {
        setAppState('processing');
    }
}

function toggleInteraction() {
    if (appState === 'idle') {
        startListening();
    } else if (appState === 'listening') {
        stopListening(false);
    } else if (appState === 'speaking' || appState === 'processing') {
        stopAllAudio();
        setAppState('idle');
    }
}

// Processing pipeline: Transcribe -> Respond -> TTS -> Play
async function processRecording() {
    if (audioChunks.length === 0) {
        setAppState('idle');
        return;
    }
    
    const audioBlob = new Blob(audioChunks, { type: 'audio/webm' });
    
    // Play default filler IMMEDIATELY to eliminate perceived latency
    stopAllAudio();
    setAppState('processing');
    
    const defaultFiller = FILLERS[FILLERS.length - 1];
    logger(`Bắt đầu phát ngay filler mặc định để giảm trễ tối đa: [${defaultFiller.id}]`);
    
    // Create assistant bubble immediately
    const messageDiv = addChatMessage('assistant', defaultFiller.text, true);
    activeBubbleParagraph = messageDiv.querySelector('.msg-bubble p');
    
    const dotsSpan = document.createElement('span');
    dotsSpan.className = 'thinking-dots';
    dotsSpan.textContent = ' 🔍...';
    activeBubbleParagraph.appendChild(dotsSpan);
    
    // Play filler audio instantly
    playFiller(defaultFiller);
    
    // Transcribe and trigger LLM background response in parallel
    transcribeAndTriggerLLM(audioBlob, messageDiv);
}

async function transcribeAndTriggerLLM(audioBlob, messageDiv) {
    try {
        const formData = new FormData();
        formData.append('file', audioBlob, 'speech.webm');
        
        const response = await fetch('/api/transcribe', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) throw new Error("Transcription failed");
        
        const data = await response.json();
        const text = data.text;
        
        if (!text) {
            logger("Không nhận diện được giọng nói hoặc khoảng lặng. Dừng filler.");
            stopAllAudio();
            messageDiv.remove(); // Remove the assistant bubble we created
            setAppState('idle');
            if (isHandsFree) {
                setTimeout(startListening, 1000);
            }
            return;
        }
        
        // We have the text! Let's display the user's message now.
        // Since we want the user's bubble to appear BEFORE the assistant's bubble, we should insert it BEFORE messageDiv!
        const userDiv = document.createElement('div');
        userDiv.className = 'chat-message user-message';
        userDiv.innerHTML = `
            <div class="msg-avatar">U</div>
            <div class="msg-bubble">
                <p>${text}</p>
            </div>
        `;
        chatMessages.insertBefore(userDiv, messageDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight;
        
        // Update the filler text on the bubble to be context-aware once transcription completes!
        const cleanPrompt = text.toLowerCase();
        let matchedFiller = FILLERS.find(f => f.keywords.some(kw => cleanPrompt.includes(kw)));
        if (matchedFiller && matchedFiller.id !== 'default') {
            logger(`Cập nhật text hiển thị phù hợp ngữ cảnh: ${matchedFiller.id}`);
            activeBubbleParagraph.innerHTML = `Dạ em nghe rõ rồi ạ. ${matchedFiller.text} <span class="thinking-dots"> 🔍...</span>`;
        }
        
        // Fetch final response in background
        fetchBackgroundResponse(text);
        
    } catch (e) {
        logger("Lỗi trong quá trình xử lý ngầm: " + e.message);
        stopAllAudio();
        messageDiv.remove();
        setAppState('idle');
        if (isHandsFree) setTimeout(startListening, 2000);
    }
}

// Connect user text prompt to Gemma model
async function askAgent(prompt) {
    setAppState('processing');
    agentStateText.textContent = 'Đang suy nghĩ...';
    
    try {
        const response = await fetch('/api/respond', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                prompt: prompt,
                history: chatHistory
            })
        });
        
        if (!response.ok) throw new Error("Agent response failed");
        
        const data = await response.json();
        const reply = data.response;
        
        addChatMessage('assistant', reply);
        
        // Save to chat history
        chatHistory.push({ role: 'user', content: prompt });
        chatHistory.push({ role: 'assistant', content: reply });
        
        // Step 3: Text-to-Speech (TTS)
        speakResponse(reply);
        
    } catch (e) {
        showToast("Lỗi khi kết nối với Mô hình Tư duy: " + e.message);
        setAppState('idle');
        if (isHandsFree) setTimeout(startListening, 2000);
    }
}

// Call VieNeu TTS and Play back audio
async function speakResponse(text) {
    setAppState('processing');
    agentStateText.textContent = 'Đang tạo giọng nói...';
    
    try {
        const selectedVoice = voiceSelect.value;
        const response = await fetch('/api/tts', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                text: text,
                voice_id: selectedVoice,
                temperature: 0.8
            })
        });
        
        if (!response.ok) throw new Error("TTS failed");
        
        const data = await response.json();
        const audioUrl = data.audio_url;
        
        // Play audio
        playAudio(audioUrl);
        
    } catch (e) {
        showToast("Không thể phát âm phản hồi. VieNeu-TTS đang offline hoặc gặp lỗi: " + e.message, "info");
        setAppState('idle');
        if (isHandsFree) setTimeout(startListening, 3000);
    }
}

function playAudio(url) {
    if (activeAudio) {
        activeAudio.pause();
    }
    
    activeAudio = new Audio(url);
    activeAudio.crossOrigin = "anonymous";
    
    // Connect visualizer to audio playback
    if (audioCtx) {
        if (activeAudioSource) {
            activeAudioSource.disconnect();
        }
        activeAudioSource = audioCtx.createMediaElementSource(activeAudio);
        
        analyser = audioCtx.createAnalyser();
        analyser.fftSize = 256;
        
        activeAudioSource.connect(analyser);
        analyser.connect(audioCtx.destination);
    }
    
    activeAudio.onplay = () => {
        setAppState('speaking');
    };
    
    activeAudio.onended = () => {
        setAppState('idle');
        // Hands free loop continuation
        if (isHandsFree) {
            setTimeout(startListening, 500);
        }
    };
    
    activeAudio.onerror = (e) => {
        showToast("Lỗi khi phát audio phản hồi.");
        setAppState('idle');
        if (isHandsFree) setTimeout(startListening, 2000);
    };
    
    activeAudio.play().catch(err => {
        console.error("Playback block: ", err);
        showToast("Bị chặn tự động phát. Vui lòng bấm vào vòng tròn để nghe phản hồi.", "info");
        setAppState('idle');
    });
}

// UI Helpers
function addChatMessage(role, text, isConcierge = false) {
    const avatar = role === 'user' ? 'U' : (isConcierge ? 'L' : 'G');
    const messageClass = role === 'user' ? 'user-message' : 'assistant-message';
    const bubbleClass = isConcierge ? 'concierge-bubble' : '';
    
    const messageDiv = document.createElement('div');
    messageDiv.className = `chat-message ${messageClass}`;
    messageDiv.innerHTML = `
        <div class="msg-avatar ${isConcierge ? 'concierge-avatar' : ''}">${avatar}</div>
        <div class="msg-bubble ${bubbleClass}">
            <p>${text}</p>
        </div>
    `;
    
    chatMessages.appendChild(messageDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    return messageDiv;
}

function clearChat() {
    chatMessages.innerHTML = '';
    chatHistory = [];
    if (activeAudio) activeAudio.pause();
    setAppState('idle');
}

// Render circular Grok-style visualizer
let angleOffset = 0;
function renderVisualizer() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    
    const centerX = canvas.width / 2;
    const centerY = canvas.height / 2;
    const baseRadius = 80;
    
    // Update animation details based on state
    let dataArray = null;
    let bufferLength = 0;
    
    if (analyser && (appState === 'listening' || appState === 'speaking')) {
        bufferLength = analyser.frequencyBinCount;
        dataArray = new Uint8Array(bufferLength);
        analyser.getByteFrequencyData(dataArray);
    }
    
    // Draw background outer glowing orbits
    ctx.beginPath();
    ctx.arc(centerX, centerY, baseRadius + 40, 0, Math.PI * 2);
    ctx.strokeStyle = 'rgba(0, 242, 254, 0.03)';
    ctx.lineWidth = 1;
    ctx.stroke();
    
    ctx.beginPath();
    ctx.arc(centerX, centerY, baseRadius + 80, 0, Math.PI * 2);
    ctx.strokeStyle = 'rgba(127, 0, 255, 0.02)';
    ctx.lineWidth = 1;
    ctx.stroke();
    
    // State-based particle/wave drawing
    if (appState === 'idle') {
        // Slow gentle breathing wave
        const pulse = 1.0 + Math.sin(Date.now() * 0.002) * 0.05;
        const radius = baseRadius * pulse;
        
        drawGlowOrb(centerX, centerY, radius, 'rgba(0, 242, 254, 0.1)', 'rgba(0, 242, 254, 0.3)');
        drawWavyRing(centerX, centerY, radius, 0, null, 'rgba(0, 242, 254, 0.4)', 2);
        
    } else if (appState === 'listening') {
        // Listening: Reactive mic visualizer (Reddish waves)
        const micAvg = getAverageLevel(dataArray);
        const radius = baseRadius + (micAvg * 80);
        
        drawGlowOrb(centerX, centerY, radius, 'rgba(239, 68, 68, 0.08)', 'rgba(239, 68, 68, 0.25)');
        drawWavyRing(centerX, centerY, radius, angleOffset, dataArray, 'rgba(239, 68, 68, 0.7)', 3);
        drawWavyRing(centerX, centerY, radius - 15, -angleOffset * 1.5, dataArray, 'rgba(239, 68, 68, 0.3)', 1.5);
        angleOffset += 0.02;
        
    } else if (appState === 'processing') {
        // Processing: Quick swirling cyan/gold rings representing thinking
        const rotationSpeed = 0.08;
        angleOffset += rotationSpeed;
        
        drawGlowOrb(centerX, centerY, baseRadius, 'rgba(245, 158, 11, 0.05)', 'rgba(245, 158, 11, 0.15)');
        
        // Multi-layered spinning loader arcs
        drawSwirlingArc(centerX, centerY, baseRadius + 15, angleOffset, 'rgba(0, 242, 254, 0.6)', 3);
        drawSwirlingArc(centerX, centerY, baseRadius + 25, -angleOffset * 1.3, 'rgba(245, 158, 11, 0.5)', 2);
        
    } else if (appState === 'speaking') {
        // Speaking: Active voice speaker (Green reactive pulses)
        const spkAvg = getAverageLevel(dataArray);
        const radius = baseRadius + (spkAvg * 90);
        
        drawGlowOrb(centerX, centerY, radius, 'rgba(16, 185, 129, 0.08)', 'rgba(16, 185, 129, 0.25)');
        drawWavyRing(centerX, centerY, radius, angleOffset, dataArray, 'rgba(16, 185, 129, 0.7)', 3);
        drawWavyRing(centerX, centerY, radius - 10, -angleOffset * 1.2, dataArray, 'rgba(0, 242, 254, 0.4)', 2);
        drawWavyRing(centerX, centerY, radius + 15, angleOffset * 0.8, dataArray, 'rgba(16, 185, 129, 0.2)', 1);
        angleOffset += 0.03;
    }
    
    requestAnimationFrame(renderVisualizer);
}

function getAverageLevel(dataArray) {
    if (!dataArray) return 0;
    let sum = 0;
    for (let i = 0; i < dataArray.length; i++) {
        sum += dataArray[i];
    }
    return sum / dataArray.length / 255;
}

function drawGlowOrb(x, y, r, innerColor, outerColor) {
    const gradient = ctx.createRadialGradient(x, y, r * 0.3, x, y, r * 1.4);
    gradient.addColorStop(0, innerColor);
    gradient.addColorStop(0.5, outerColor);
    gradient.addColorStop(1, 'transparent');
    
    ctx.beginPath();
    ctx.arc(x, y, r * 1.4, 0, Math.PI * 2);
    ctx.fillStyle = gradient;
    ctx.fill();
}

function drawWavyRing(centerX, centerY, radius, rotation, dataArray, strokeStyle, lineWidth) {
    const pointsCount = 100;
    ctx.beginPath();
    ctx.strokeStyle = strokeStyle;
    ctx.lineWidth = lineWidth;
    
    for (let i = 0; i <= pointsCount; i++) {
        const theta = (i / pointsCount) * Math.PI * 2 + rotation;
        
        let offset = 0;
        if (dataArray && dataArray.length > 0) {
            const dataIndex = Math.floor((i / pointsCount) * dataArray.length * 0.6); // use lower frequencies mainly
            offset = (dataArray[dataIndex] / 255) * 45;
        } else {
            // Idle wavy motion
            offset = Math.sin(i * 0.25 + Date.now() * 0.005) * 4;
        }
        
        const r = radius + offset;
        const x = centerX + Math.cos(theta) * r;
        const y = centerY + Math.sin(theta) * r;
        
        if (i === 0) {
            ctx.moveTo(x, y);
        } else {
            ctx.lineTo(x, y);
        }
    }
    ctx.closePath();
    ctx.stroke();
}

function drawSwirlingArc(x, y, r, angle, color, thickness) {
    ctx.beginPath();
    ctx.arc(x, y, r, angle, angle + Math.PI * 0.7);
    ctx.strokeStyle = color;
    ctx.lineWidth = thickness;
    ctx.lineCap = 'round';
    ctx.stroke();
}

function logger(msg) {
    console.log(`[GrokVoice] ${msg}`);
}

// ==========================================
// CONCIERGE / FOREGROUND AUDIO PIPELINE
// ==========================================

function stopAllAudio() {
    if (currentFillerAudio) {
        currentFillerAudio.pause();
        currentFillerAudio = null;
    }
    if (currentReplyAudio) {
        currentReplyAudio.pause();
        currentReplyAudio = null;
    }
    if (activeAudio) {
        activeAudio.pause();
        activeAudio = null;
    }
    playReplyWhenReady = false;
    isReplyReady = false;
    activeBubbleParagraph = null;
    
    // Clear audio queue
    audioQueue = [];
    isPlayingQueue = false;
    playQueueWhenReady = false;
}

async function precacheFillers() {
    if (isPrecaching) return;
    isPrecaching = true;
    logger("Đang tải trước âm thanh câu giờ (filler audios) song song...");
    const voiceId = voiceSelect.value;
    
    const promises = FILLERS.map(async (filler) => {
        const cacheKey = `${voiceId}_${filler.id}`;
        if (cachedFillerUrls.has(cacheKey)) return;
        try {
            const response = await fetch('/api/tts', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    text: filler.text,
                    voice_id: voiceId,
                    temperature: 0.8
                })
            });
            if (response.ok) {
                const data = await response.json();
                cachedFillerUrls.set(cacheKey, data.audio_url);
                logger(`Đã tải trước filler: ${filler.id}`);
            }
        } catch (e) {
            logger(`Lỗi khi tải trước filler ${filler.id}: ${e.message}`);
        }
    });
    
    await Promise.all(promises);
    isPrecaching = false;
    logger("Hoàn tất tải trước toàn bộ âm thanh câu giờ.");
}

async function startConciergeFlow(prompt) {
    stopAllAudio();
    setAppState('processing');
    
    // 1. Identify the filler
    const cleanPrompt = prompt.toLowerCase();
    let matchedFiller = FILLERS.find(f => f.keywords.some(kw => cleanPrompt.includes(kw))) || FILLERS[FILLERS.length - 1];
    
    logger(`Tìm thấy filler phù hợp cho prompt: "${prompt}" -> [${matchedFiller.id}]`);
    
    // 2. Create the Assistant chat bubble with the filler text and a "thinking dots" indicator
    const messageDiv = addChatMessage('assistant', matchedFiller.text, true);
    activeBubbleParagraph = messageDiv.querySelector('.msg-bubble p');
    
    // Append the thinking dots HTML element
    const dotsSpan = document.createElement('span');
    dotsSpan.className = 'thinking-dots';
    dotsSpan.textContent = ' 🔍...';
    activeBubbleParagraph.appendChild(dotsSpan);
    
    // 3. Play the Filler Audio (in parallel with the LLM call)
    playFiller(matchedFiller);
    
    // 4. Fetch the final LLM response
    fetchBackgroundResponse(prompt);
}

async function playFiller(filler) {
    const voiceId = voiceSelect.value;
    const cacheKey = `${voiceId}_${filler.id}`;
    let audioUrl = cachedFillerUrls.get(cacheKey);
    
    if (!audioUrl) {
        logger(`Chưa có cache cho filler: ${filler.id}. Đang tạo TTS trực tiếp...`);
        try {
            const response = await fetch('/api/tts', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    text: filler.text,
                    voice_id: voiceId,
                    temperature: 0.8
                })
            });
            if (!response.ok) throw new Error("TTS failed");
            const data = await response.json();
            audioUrl = data.audio_url;
            cachedFillerUrls.set(cacheKey, audioUrl); // cache for future use
        } catch (e) {
            logger(`Lỗi khi tạo TTS cho filler: ${e.message}`);
            return;
        }
    }
    
    // Play the filler audio
    currentFillerAudio = new Audio(audioUrl);
    currentFillerAudio.crossOrigin = "anonymous";
    currentFillerAudio.load();
    
    // Connect visualizer to audio playback
    if (audioCtx) {
        if (activeAudioSource) {
            activeAudioSource.disconnect();
        }
        activeAudioSource = audioCtx.createMediaElementSource(currentFillerAudio);
        
        analyser = audioCtx.createAnalyser();
        analyser.fftSize = 256;
        
        activeAudioSource.connect(analyser);
        analyser.connect(audioCtx.destination);
    }
    
    currentFillerAudio.onplay = () => {
        setAppState('speaking');
        agentStateText.textContent = 'Đang tiếp nhận...';
    };
    
    currentFillerAudio.onended = () => {
        currentFillerAudio = null;
        logger("Âm thanh câu giờ kết thúc.");
        
        // If the queue has elements, play the first one!
        if (audioQueue.length > 0) {
            logger("Phần đầu tiên của câu phản hồi đã sẵn sàng, phát ngay lập tức.");
            playNextInQueue();
        } else {
            logger("Phần đầu tiên chưa sẵn sàng. Đang chờ...");
            setAppState('processing');
            agentStateText.textContent = 'Đang tổng hợp thông tin...';
            playQueueWhenReady = true;
        }
    };
    
    currentFillerAudio.onerror = (e) => {
        logger("Lỗi phát âm thanh câu giờ. Nhảy trực tiếp sang hàng đợi.");
        currentFillerAudio = null;
        if (audioQueue.length > 0) {
            playNextInQueue();
        } else {
            playQueueWhenReady = true;
        }
    };
    
    currentFillerAudio.play().catch(err => {
        logger("Không thể tự động phát âm thanh câu giờ: " + err.message);
        playQueueWhenReady = true;
    });
}

async function fetchBackgroundResponse(prompt) {
    playReplyWhenReady = false;
    isReplyReady = false;
    currentReplyAudio = null;
    currentFullReplyText = "";
    
    // Clear audio queue
    audioQueue = [];
    isPlayingQueue = false;
    playQueueWhenReady = false;
    
    const startTime = Date.now();
    let addedReplyLabel = false;
    let sentenceBuffer = "";
    
    try {
        const response = await fetch('/api/respond/stream', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                prompt: prompt,
                history: chatHistory
            })
        });
        
        if (!response.ok) throw new Error("Agent response streaming failed");
        
        const reader = response.body.getReader();
        const decoder = new TextDecoder("utf-8");
        let dotsRemoved = false;
        
        while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            
            const chunk = decoder.decode(value, { stream: true });
            if (!chunk) continue;
            
            sentenceBuffer += chunk;
            currentFullReplyText += chunk;
            
            // Remove thinking dots
            if (!dotsRemoved && activeBubbleParagraph) {
                const dots = activeBubbleParagraph.querySelector('.thinking-dots');
                if (dots) dots.remove();
                dotsRemoved = true;
            }
            
            // Update UI with the text stream (prepend "Trợ lý:" once)
            if (activeBubbleParagraph) {
                if (!addedReplyLabel) {
                    activeBubbleParagraph.innerHTML += ` <br><br><strong>Trợ lý:</strong> `;
                    addedReplyLabel = true;
                }
                // Append text chunk directly to UI
                activeBubbleParagraph.innerHTML += chunk;
            }
            
            // Look for sentence boundaries: . ? ! or newline
            let sentenceEndIdx = findFirstSentenceEnd(sentenceBuffer);
            while (sentenceEndIdx !== -1) {
                const rawSentence = sentenceBuffer.substring(0, sentenceEndIdx + 1);
                sentenceBuffer = sentenceBuffer.substring(sentenceEndIdx + 1);
                
                // Process and synthesize this sentence
                const cleanSentence = cleanTextForTTS(rawSentence);
                if (cleanSentence.trim().length > 1) {
                    synthesizeAndQueueSentence(cleanSentence);
                }
                
                sentenceEndIdx = findFirstSentenceEnd(sentenceBuffer);
            }
        }
        
        // Synthesize any remaining text in the buffer
        if (sentenceBuffer.trim().length > 0) {
            const cleanSentence = cleanTextForTTS(sentenceBuffer);
            if (cleanSentence.trim().length > 1) {
                synthesizeAndQueueSentence(cleanSentence);
            }
        }
        
        logger(`Luồng text LLM hoàn tất trong ${(Date.now() - startTime) / 1000}s. Tổng độ dài: ${currentFullReplyText.length} ký tự.`);
        
        // Save to chat history
        chatHistory.push({ role: 'user', content: prompt });
        chatHistory.push({ role: 'assistant', content: currentFullReplyText });
        
    } catch (e) {
        logger("Lỗi trong quá trình nhận phản hồi: " + e.message);
        stopAllAudio();
        setAppState('idle');
        if (isHandsFree) setTimeout(startListening, 2000);
    }
}

function findFirstSentenceEnd(text) {
    // Look for sentence endings (., ?, !, newline, or semicolon) that are not part of decimals (e.g. 1.5)
    const regex = /[.?!;\n]/g;
    let match;
    while ((match = regex.exec(text)) !== null) {
        const idx = match.index;
        if (text[idx] === '.') {
            const prevChar = text[idx - 1];
            const nextChar = text[idx + 1];
            if (prevChar >= '0' && prevChar <= '9' && nextChar >= '0' && nextChar <= '9') {
                continue; // Decimal dot, ignore
            }
        }
        return idx;
    }
    return -1;
}

function cleanTextForTTS(text) {
    let clean = text.replace(/[*#`]/g, '');
    clean = clean.replace(/\[([^\]]+)\]\([^\)]+\)/g, '$1'); // markdown links
    clean = clean.replace(/https?:\/\/\S+/g, ''); // raw urls
    clean = clean.replace(/\n+/g, ' '); // newlines
    return clean.trim();
}

async function synthesizeAndQueueSentence(sentenceText) {
    const voiceId = voiceSelect.value;
    logger(`Đang tổng hợp TTS cho câu: "${sentenceText}"`);
    try {
        const response = await fetch('/api/tts', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                text: sentenceText,
                voice_id: voiceId,
                temperature: 0.8
            })
        });
        
        if (!response.ok) throw new Error("TTS synthesis failed");
        
        const data = await response.json();
        const audioUrl = data.audio_url;
        
        logger(`Đã tổng hợp xong TTS cho câu. Thêm vào hàng đợi phát: "${sentenceText.substring(0, 30)}..."`);
        addToAudioQueue(audioUrl);
        
    } catch (e) {
        logger("Lỗi tổng hợp câu: " + e.message);
    }
}

function addToAudioQueue(audioUrl) {
    const audio = new Audio(audioUrl);
    audio.crossOrigin = "anonymous";
    audio.load(); // Pre-buffering!
    audioQueue.push(audio);
    
    // If the filler is still playing, we can interrupt it to start the real response!
    if (currentFillerAudio) {
        logger("Phần câu trả lời đầu tiên đã sẵn sàng. Dừng filler và chuẩn bị phát sau 0.5s.");
        
        // Disable onended handler so it doesn't trigger playNextInQueue twice
        currentFillerAudio.onended = null;
        
        const filler = currentFillerAudio;
        currentFillerAudio = null;
        
        // Fade out filler audio smoothly over 200ms to avoid clicks
        let fadeInterval = setInterval(() => {
            if (filler.volume > 0.1) {
                filler.volume -= 0.15;
            } else {
                clearInterval(fadeInterval);
                filler.pause();
            }
        }, 30);
        
        // Wait exactly 0.5s then play the response
        setTimeout(() => {
            logger("Khoảng nghỉ 0.5s kết thúc. Bắt đầu phát câu trả lời.");
            playNextInQueue();
        }, 500);
        
    } else if (playQueueWhenReady && !isPlayingQueue) {
        logger("Nhận được âm thanh đầu tiên từ hàng đợi. Bắt đầu phát.");
        playQueueWhenReady = false;
        playNextInQueue();
    }
}

function playNextInQueue() {
    if (audioQueue.length === 0) {
        isPlayingQueue = false;
        // If everything finished playing, return to idle
        logger("Tất cả âm thanh trong hàng đợi đã phát xong. Quay về trạng thái chờ.");
        stopAllAudio();
        setAppState('idle');
        if (isHandsFree) {
            setTimeout(startListening, 500);
        }
        return;
    }
    
    isPlayingQueue = true;
    const audio = audioQueue.shift(); // Already pre-buffered Audio object
    
    activeAudio = audio; // Track active audio to allow stopping
    
    // Connect visualizer
    if (audioCtx) {
        if (activeAudioSource) {
            activeAudioSource.disconnect();
        }
        activeAudioSource = audioCtx.createMediaElementSource(audio);
        analyser = audioCtx.createAnalyser();
        analyser.fftSize = 256;
        activeAudioSource.connect(analyser);
        analyser.connect(audioCtx.destination);
    }
    
    audio.onplay = () => {
        setAppState('speaking');
        agentStateText.textContent = 'Đang trả lời...';
    };
    
    audio.onended = () => {
        activeAudio = null;
        playNextInQueue();
    };
    
    audio.onerror = (e) => {
        logger("Lỗi phát âm thanh từ hàng đợi.");
        activeAudio = null;
        playNextInQueue();
    };
    
    audio.play().catch(err => {
        logger("Lỗi phát hàng đợi: " + err.message);
        activeAudio = null;
        playNextInQueue();
    });
}
