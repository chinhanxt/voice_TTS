// State management
let appState = 'idle'; // idle, listening, processing, speaking
let mediaRecorder = null;
let audioChunks = [];
let silenceTimer = null;
let silenceThreshold = 0.015; // Noise threshold (adjustable)
let speakStartTime = 0;
let lastSoundTime = 0;
let isHandsFree = false;
let isFillerEnabled = true;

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
let isStreamingResponse = false;
let streamAbortController = null;

const FILLERS = [
    {
        id: 'daily_life',
        keywords: ['cuộc sống', 'hằng ngày', 'sinh hoạt', 'đời sống'],
        texts: [
            'Dạ em nghe đây ạ, chủ đề về cuộc sống hàng ngày đúng không anh, anh đợi em một chút nhé...',
            'Vâng ạ, để em chia sẻ chút kinh nghiệm về đời sống thường ngày với anh nha, đợi em tí...',
            'Dạ, chủ đề sinh hoạt đời sống đúng không anh, chờ em một chút em tra cứu thông tin nhé...'
        ]
    },
    {
        id: 'health',
        keywords: ['sức khỏe', 'thể thao', 'dinh dưỡng', 'tập luyện', 'ăn uống', 'ngủ', 'bệnh', 'đau'],
        texts: [
            'Dạ em đã nhận được câu hỏi về sức khỏe và lối sống rồi, anh đợi em tìm thông tin hữu ích nhé...',
            'Dạ, để em tra cứu các lời khuyên y khoa và chế độ dinh dưỡng tốt nhất gửi anh nha, chờ em chút...',
            'Vấn đề sức khỏe và luyện tập đúng không anh, đợi em vài giây em xem thông tin nhé...'
        ]
    },
    {
        id: 'cooking',
        keywords: ['nấu ăn', 'công thức', 'bữa tối', 'món ăn', 'nấu', 'bếp', 'ăn gì'],
        texts: [
            'Dạ để em tìm một công thức nấu ăn ngon miệng và dễ làm cho anh ngay nhé...',
            'Món ăn ngon và công thức chuẩn đúng không anh, đợi em chút em gợi ý ngay đây...',
            'Dạ, chủ đề bếp núc nấu nướng em rất hào hứng, chờ em một tí em tìm công thức nhé...'
        ]
    },
    {
        id: 'productivity',
        keywords: ['hiệu quả', 'công việc', 'quản lý thời gian', 'làm việc', 'tập trung', 'năng suất'],
        texts: [
            'Dạ cách để làm việc hiệu quả và quản lý thời gian tốt hơn đúng không anh, đợi em một chút nhé...',
            'Dạ, tăng hiệu suất công việc và tập trung tốt hơn đúng không anh, chờ em vài giây nhé...',
            'Vâng, để em tìm các phương pháp tối ưu hóa thời gian và làm việc năng suất cho anh nha...'
        ]
    },
    {
        id: 'learning',
        keywords: ['học tập', 'ngôn ngữ', 'tiếng anh', 'kỹ năng', 'học', 'nghiên cứu'],
        texts: [
            'Dạ về việc học tập và phát triển kỹ năng mới, để em tìm phương pháp hiệu quả nhất nhé...',
            'Dạ, học tập và rèn luyện kiến thức đúng không anh, anh chờ em một chút em tra cứu nhé...',
            'Vấn đề học ngoại ngữ và kỹ năng mới đúng không anh, đợi em một chút em tìm tài liệu nha...'
        ]
    },
    {
        id: 'default',
        keywords: [],
        texts: [
            'Dạ em đã nhận được câu hỏi của anh rồi, anh chờ em một chút nhé...',
            'Vâng ạ, thông tin này rất hay, anh đợi em vài giây để em suy nghĩ và trả lời nhé...',
            'Dạ em nghe rõ rồi ạ, anh chờ em một chút để em chuẩn bị câu trả lời tốt nhất nha...'
        ]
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
const fillerToggle = document.getElementById('filler-toggle');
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
    fillerToggle.addEventListener('change', (e) => {
        isFillerEnabled = e.target.checked;
        logger(`Trạng thái loa câu giờ: ${isFillerEnabled ? 'Bật' : 'Tắt'}`);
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
    
    // Bind TikTok Live controls
    const tiktokConnectBtn = document.getElementById('tiktok-connect-btn');
    if (tiktokConnectBtn) {
        tiktokConnectBtn.addEventListener('click', toggleTikTokConnection);
    }

    async function updateRespondAllState(respondAll) {
        const response = await fetch('/api/tiktok/respond_all', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ respond_all: respondAll })
        });
        if (!response.ok) {
            throw new Error("Lỗi cập nhật cấu hình trả lời");
        }
        const data = await response.json();
        showToast(data.message, "success");
    }

    async function updateReadCommentsState(readComments) {
        const response = await fetch('/api/tiktok/read_comments', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ read_comments: readComments })
        });
        if (!response.ok) {
            throw new Error("Lỗi cập nhật cấu hình đọc");
        }
        const data = await response.json();
        showToast(data.message, "success");
    }

    const respondAllToggle = document.getElementById('tiktok-respond-all');
    const readCommentsToggle = document.getElementById('tiktok-read-comments');

    if (respondAllToggle) {
        respondAllToggle.addEventListener('change', async (e) => {
            const respondAll = e.target.checked;
            try {
                if (respondAll && readCommentsToggle && readCommentsToggle.checked) {
                    readCommentsToggle.checked = false;
                    await updateReadCommentsState(false);
                }
                await updateRespondAllState(respondAll);
            } catch (err) {
                showToast("Không thể cập nhật: " + err.message, "error");
                e.target.checked = !respondAll;
            }
        });
    }

    if (readCommentsToggle) {
        readCommentsToggle.addEventListener('change', async (e) => {
            const readComments = e.target.checked;
            try {
                if (readComments && respondAllToggle && respondAllToggle.checked) {
                    respondAllToggle.checked = false;
                    await updateRespondAllState(false);
                }
                await updateReadCommentsState(readComments);
            } catch (err) {
                showToast("Không thể cập nhật: " + err.message, "error");
                e.target.checked = !readComments;
            }
        });
    }
    
    // Bind TikTok Keywords management UI
    const keywordsBtn = document.getElementById('tiktok-keywords-btn');
    const keywordsModal = document.getElementById('keywords-modal');
    const closeKeywordsModal = document.getElementById('close-keywords-modal');
    const keywordsList = document.getElementById('tiktok-keywords-list');
    const newKeywordInput = document.getElementById('new-keyword-input');
    const addKeywordBtn = document.getElementById('add-keyword-btn');
    
    if (keywordsBtn && keywordsModal) {
        keywordsBtn.addEventListener('click', () => {
            keywordsModal.classList.add('active');
            loadBannedKeywords();
        });
    }
    
    if (closeKeywordsModal && keywordsModal) {
        closeKeywordsModal.addEventListener('click', () => {
            keywordsModal.classList.remove('active');
        });
        
        // Click outside content to close
        keywordsModal.addEventListener('click', (e) => {
            if (e.target === keywordsModal) {
                keywordsModal.classList.remove('active');
            }
        });
    }
    
    async function loadBannedKeywords() {
        try {
            const response = await fetch('/api/tiktok/keywords');
            if (response.ok) {
                const data = await response.json();
                renderKeywordBadges(data.keywords);
            }
        } catch (e) {
            logger("Không thể tải danh sách từ khóa cấm: " + e.message);
        }
    }
    
    function renderKeywordBadges(keywords) {
        if (!keywordsList) return;
        keywordsList.innerHTML = '';
        if (keywords.length === 0) {
            keywordsList.innerHTML = '<span style="font-size:11px; opacity:0.6; padding: 4px;">Trống</span>';
            return;
        }
        keywords.forEach(kw => {
            const badge = document.createElement('span');
            badge.className = 'keyword-badge';
            badge.textContent = kw;
            
            const removeBtn = document.createElement('span');
            removeBtn.className = 'remove-btn';
            removeBtn.textContent = '×';
            removeBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                removeBannedKeyword(kw);
            });
            
            badge.appendChild(removeBtn);
            keywordsList.appendChild(badge);
        });
    }
    
    async function removeBannedKeyword(keyword) {
        try {
            const response = await fetch('/api/tiktok/keywords/remove', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ keyword })
            });
            if (response.ok) {
                const data = await response.json();
                renderKeywordBadges(data.keywords);
                showToast(`Đã xóa từ cấm: ${keyword}`, 'success');
            }
        } catch (e) {
            showToast("Lỗi khi xóa từ khóa cấm: " + e.message);
        }
    }
    
    if (addKeywordBtn && newKeywordInput) {
        addKeywordBtn.addEventListener('click', async () => {
            const keyword = newKeywordInput.value.trim();
            if (!keyword) return;
            try {
                const response = await fetch('/api/tiktok/keywords', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ keyword })
                });
                if (response.ok) {
                    const data = await response.json();
                    renderKeywordBadges(data.keywords);
                    newKeywordInput.value = '';
                    showToast(`Đã thêm từ cấm: ${keyword}`, 'success');
                }
            } catch (e) {
                showToast("Lỗi khi thêm từ khóa cấm: " + e.message);
            }
        });
        
        newKeywordInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                addKeywordBtn.click();
            }
        });
    }
    
    // Initialize TikTok WebSocket status monitoring
    initTikTokWS();
    
    // Tab switching logic
    const tabButtons = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');
    
    tabButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const tabName = btn.getAttribute('data-tab');
            
            // Toggle active buttons
            tabButtons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            
            // Toggle active content
            tabContents.forEach(content => {
                content.classList.remove('active');
                if (content.id === `tab-${tabName}-content`) {
                    content.classList.add('active');
                }
            });
            
            // Trigger canvas resize to ensure visualizer renders correctly on return
            if (tabName === 'agent') {
                resizeCanvas();
            }
        });
    });
    
    // Bind TikTok Clear Log button
    const clearTiktokLogBtn = document.getElementById('clear-tiktok-log');
    if (clearTiktokLogBtn) {
        clearTiktokLogBtn.addEventListener('click', () => {
            const logContainer = document.getElementById('tiktok-events-log');
            if (logContainer) {
                logContainer.innerHTML = '<div class="empty-log-state">Chưa có bình luận nào...</div>';
            }
        });
    }
    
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

// Helper to remove all emojis and icons
function removeEmojis(str) {
    if (!str) return '';
    return Array.from(str)
        .filter(c => {
            const code = c.codePointAt(0);
            return code < 0x10000 && !(code >= 0x2600 && code <= 0x27BF);
        })
        .join('');
}

function formatResponseForUI(text) {
    if (!text) return '';
    let html = text;
    // Remove bracket expressions like [cười], [thở dài], [hắng giọng] from UI
    html = html.replace(/\[cười\]/g, '');
    html = html.replace(/\[thở dài\]/g, '');
    html = html.replace(/\[hắng giọng\]/g, '');
    
    // Remove bold markdown asterisks
    html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    // Remove italic markdown asterisks
    html = html.replace(/\*([^*]+)\*/g, '<em>$1</em>');
    // Replace list bullets at start of lines
    html = html.replace(/^\s*[-+*]\s+/gm, '• ');
    return html;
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
        updateStatusLight('status-tts', health.kokoro_connected);
        
        if (!health.ollama_connected) {
            showToast("Không tìm thấy Ollama hoặc Gemma 2. Vui lòng đảm bảo Ollama đang hoạt động và đã tải mô hình gemma2:2b.", "error");
        }
        if (!health.kokoro_connected) {
            showToast("Hệ thống phát âm Kokoro-TTS chưa được bật. Phản hồi sẽ không có giọng phát âm.", "error");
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
            if (voice.id === 'diem_trinh') option.selected = true;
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
            speechPreviewText.textContent = '';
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
        if (now - speakStartTime > 300) {
            speechPreviewText.textContent = "Hệ thống đang thu âm giọng của bạn...";
        }
    }
    
    // Silence detection: If silence lasts longer than 0.45s after user has started speaking
    if (now - lastSoundTime > 450 && now - speakStartTime > 450) {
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
    
    if (isFillerEnabled) {
        const defaultFiller = FILLERS[FILLERS.length - 1];
        const textIndex = Math.floor(Math.random() * defaultFiller.texts.length);
        const defaultText = defaultFiller.texts[textIndex];
        logger(`Bắt đầu phát ngay filler mặc định để giảm trễ tối đa: [${defaultFiller.id}_${textIndex}]`);
        
        // Create assistant bubble immediately
        const messageDiv = addChatMessage('assistant', defaultText, true);
        activeBubbleParagraph = messageDiv.querySelector('.msg-bubble p');
        
        const dotsSpan = document.createElement('span');
        dotsSpan.className = 'thinking-dots';
        dotsSpan.textContent = ' 🔍...';
        activeBubbleParagraph.appendChild(dotsSpan);
        
        // Play filler audio instantly
        playFiller(defaultFiller, textIndex);
        
        // Transcribe and trigger LLM background response in parallel
        transcribeAndTriggerLLM(audioBlob, messageDiv);
    } else {
        logger(`Xử lý yêu cầu trực tiếp, không sử dụng filler.`);
        activeBubbleParagraph = null;
        transcribeAndTriggerLLM(audioBlob, null);
    }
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
            if (messageDiv) messageDiv.remove(); // Remove the assistant bubble we created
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
        if (messageDiv) {
            chatMessages.insertBefore(userDiv, messageDiv);
        } else {
            chatMessages.appendChild(userDiv);
        }
        chatMessages.scrollTop = chatMessages.scrollHeight;
        
        // Update the filler text on the bubble to be context-aware once transcription completes!
        const cleanPrompt = text.toLowerCase();
        let matchedFiller = FILLERS.find(f => f.keywords.some(kw => cleanPrompt.includes(kw)));
        if (matchedFiller && matchedFiller.id !== 'default') {
            const matchedIndex = Math.floor(Math.random() * matchedFiller.texts.length);
            const matchedText = matchedFiller.texts[matchedIndex];
            logger(`Cập nhật text hiển thị phù hợp ngữ cảnh: ${matchedFiller.id}_${matchedIndex}`);
            if (isFillerEnabled && activeBubbleParagraph) {
                activeBubbleParagraph.innerHTML = `Dạ em nghe rõ rồi ạ. ${matchedText} <span class="thinking-dots"> 🔍...</span>`;
            } else if (activeBubbleParagraph) {
                activeBubbleParagraph.innerHTML = `Dạ em nghe rõ rồi ạ. Đang chuẩn bị câu trả lời... <span class="thinking-dots"> 🔍...</span>`;
            }
        }
        
        // Fetch final response in background
        fetchBackgroundResponse(text);
        
    } catch (e) {
        logger("Lỗi trong quá trình xử lý ngầm: " + e.message);
        stopAllAudio();
        if (messageDiv) messageDiv.remove();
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
        const reply = removeEmojis(data.response);
        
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

// Call Kokoro TTS and Play back audio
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
        showToast("Không thể phát âm phản hồi. Kokoro-TTS đang offline hoặc gặp lỗi: " + e.message, "info");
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
    const avatar = role === 'user' ? 'U' : 'A';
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
    
    // Compute volume levels for animation
    const audioLevel = getAverageLevel(dataArray);
    

    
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
    if (streamAbortController) {
        try {
            streamAbortController.abort();
        } catch (err) {
            logger("Lỗi khi abort stream: " + err.message);
        }
        streamAbortController = null;
    }
    isStreamingResponse = false;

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
    
    const promises = [];
    FILLERS.forEach((filler) => {
        filler.texts.forEach((text, index) => {
            const cacheKey = `${voiceId}_${filler.id}_${index}`;
            if (cachedFillerUrls.has(cacheKey)) return;
            promises.push((async () => {
                try {
                    const response = await fetch('/api/tts', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({
                            text: text,
                            voice_id: voiceId,
                            temperature: 0.8
                        })
                    });
                    if (response.ok) {
                        const data = await response.json();
                        cachedFillerUrls.set(cacheKey, data.audio_url);
                        logger(`Đã tải trước filler: ${filler.id}_${index}`);
                    }
                } catch (e) {
                    logger(`Lỗi khi tải trước filler ${filler.id}_${index}: ${e.message}`);
                }
            })());
        });
    });
    
    await Promise.all(promises);
    isPrecaching = false;
    logger("Hoàn tất tải trước toàn bộ âm thanh câu giờ.");
}

async function startConciergeFlow(prompt) {
    stopAllAudio();
    setAppState('processing');
    
    if (isFillerEnabled) {
        // 1. Identify the filler
        const cleanPrompt = prompt.toLowerCase();
        let matchedFiller = FILLERS.find(f => f.keywords.some(kw => cleanPrompt.includes(kw))) || FILLERS[FILLERS.length - 1];
        const textIndex = Math.floor(Math.random() * matchedFiller.texts.length);
        const fillerText = matchedFiller.texts[textIndex];
        
        logger(`Tìm thấy filler phù hợp cho prompt: "${prompt}" -> [${matchedFiller.id}_${textIndex}]`);
        
        // 2. Create the Assistant chat bubble with the filler text and a "thinking dots" indicator
        const messageDiv = addChatMessage('assistant', fillerText, true);
        activeBubbleParagraph = messageDiv.querySelector('.msg-bubble p');
        
        // Append the thinking dots HTML element
        const dotsSpan = document.createElement('span');
        dotsSpan.className = 'thinking-dots';
        dotsSpan.textContent = ' 🔍...';
        activeBubbleParagraph.appendChild(dotsSpan);
        
        // 3. Play the Filler Audio (in parallel with the LLM call)
        playFiller(matchedFiller, textIndex);
    } else {
        logger(`Nhận câu hỏi gợi ý với filler OFF. Chờ kết quả LLM trực tiếp.`);
        activeBubbleParagraph = null;
    }
    
    // 4. Fetch the final LLM response
    fetchBackgroundResponse(prompt);
}

async function playFiller(filler, textIndex) {
    const voiceId = voiceSelect.value;
    const cacheKey = `${voiceId}_${filler.id}_${textIndex}`;
    let audioUrl = cachedFillerUrls.get(cacheKey);
    const fillerText = filler.texts[textIndex];
    
    if (!audioUrl) {
        logger(`Chưa có cache cho filler: ${filler.id}_${textIndex}. Đang tạo TTS trực tiếp...`);
        try {
            const response = await fetch('/api/tts', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    text: fillerText,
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
    if (streamAbortController) {
        try {
            streamAbortController.abort();
        } catch (err) {
            // ignore
        }
    }
    streamAbortController = new AbortController();
    const currentController = streamAbortController;
    isStreamingResponse = true;

    playReplyWhenReady = false;
    isReplyReady = false;
    currentReplyAudio = null;
    currentFullReplyText = "";
    
    // Clear audio queue
    audioQueue = [];
    isPlayingQueue = false;
    playQueueWhenReady = !isFillerEnabled;
    
    const startTime = Date.now();
    let addedReplyLabel = false;
    let sentenceBuffer = "";
    
    try {
        const response = await fetch('/api/respond/stream', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            signal: currentController.signal,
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
            
            const cleanChunk = removeEmojis(chunk);
            
            sentenceBuffer += cleanChunk;
            currentFullReplyText += cleanChunk;
            
            // If activeBubbleParagraph is null, we create it dynamically when the first LLM token arrives!
            if (!activeBubbleParagraph) {
                const newAssistantDiv = document.createElement('div');
                newAssistantDiv.className = 'chat-message assistant-message';
                newAssistantDiv.innerHTML = `
                    <div class="msg-avatar">A</div>
                    <div class="msg-bubble">
                        <p><strong>Trợ lý:</strong> <span class="assistant-reply-text"></span></p>
                    </div>
                `;
                chatMessages.appendChild(newAssistantDiv);
                chatMessages.scrollTop = chatMessages.scrollHeight;
                activeBubbleParagraph = newAssistantDiv.querySelector('.msg-bubble p');
                addedReplyLabel = true;
                dotsRemoved = true;
            }
            
            // Remove thinking dots
            if (!dotsRemoved && activeBubbleParagraph) {
                const dots = activeBubbleParagraph.querySelector('.thinking-dots');
                if (dots) dots.remove();
                dotsRemoved = true;
            }
            
            // Update UI with the text stream (prepend "Trợ lý:" once)
            if (activeBubbleParagraph) {
                if (!addedReplyLabel) {
                    activeBubbleParagraph.innerHTML += ` <br><br><strong>Trợ lý:</strong> <span class="assistant-reply-text"></span>`;
                    addedReplyLabel = true;
                }
                const replySpan = activeBubbleParagraph.querySelector('.assistant-reply-text');
                if (replySpan) {
                    replySpan.innerHTML = formatResponseForUI(currentFullReplyText);
                }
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
        if (streamAbortController === currentController) {
            isStreamingResponse = false;
            streamAbortController = null;
        }
        
        // Save to chat history
        chatHistory.push({ role: 'user', content: prompt });
        chatHistory.push({ role: 'assistant', content: currentFullReplyText });
        
    } catch (e) {
        if (e.name === 'AbortError') {
            logger("Yêu cầu stream bị hủy bỏ (Aborted).");
        } else {
            logger("Lỗi trong quá trình nhận phản hồi: " + e.message);
            stopAllAudio();
            setAppState('idle');
            if (isHandsFree) setTimeout(startListening, 2000);
        }
        if (streamAbortController === currentController) {
            isStreamingResponse = false;
            streamAbortController = null;
        }
    }
}

function findFirstSentenceEnd(text) {
    // 1. Check if there is an incomplete emotion tag like "[cười" without closing "]"
    const lastOpen = text.lastIndexOf('[');
    const lastClose = text.lastIndexOf(']');
    const incompleteTag = lastOpen > lastClose;
    
    // 2. Look for sentence endings (., ?, !, newline, or semicolon) that are not part of decimals (e.g. 1.5)
    const sentenceRegex = /[.?!;\n]/g;
    let match;
    let firstSentenceEnd = -1;
    while ((match = sentenceRegex.exec(text)) !== null) {
        const idx = match.index;
        if (text[idx] === '.') {
            const prevChar = text[idx - 1];
            const nextChar = text[idx + 1];
            if (prevChar >= '0' && prevChar <= '9' && nextChar >= '0' && nextChar <= '9') {
                continue; // Decimal dot, ignore
            }
        }
        // If there's an incomplete tag before this index, don't split yet
        if (incompleteTag && idx > lastOpen) {
            continue;
        }
        firstSentenceEnd = idx;
        break;
    }
    
    // 3. Look for phrase endings (comma or colon) to split early
    const phraseRegex = /[,:]/g;
    let firstPhraseEnd = -1;
    while ((match = phraseRegex.exec(text)) !== null) {
        const idx = match.index;
        
        // If there's an incomplete tag before this index, don't split yet
        if (incompleteTag && idx > lastOpen) {
            continue;
        }
        
        // Split at phrase boundary only if the text before it has enough words (>= 4 words)
        const textBefore = text.substring(0, idx);
        const words = textBefore.trim().split(/\s+/).filter(w => w.length > 0);
        if (words.length >= 4) {
            firstPhraseEnd = idx;
            break;
        }
    }
    
    // 4. Return the earliest boundary found
    if (firstSentenceEnd !== -1 && firstPhraseEnd !== -1) {
        return Math.min(firstSentenceEnd, firstPhraseEnd);
    }
    if (firstSentenceEnd !== -1) return firstSentenceEnd;
    if (firstPhraseEnd !== -1) return firstPhraseEnd;
    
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
        if (isStreamingResponse) {
            logger("Hàng đợi tạm thời trống nhưng LLM vẫn đang stream. Chờ câu tiếp theo...");
            playQueueWhenReady = true;
            return;
        }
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

// TikTok Live Integration Logic
let tiktokWS = null;

function initTikTokWS() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/api/tiktok/ws`;
    
    logger(`Đang kết nối WebSocket giám sát TikTok: ${wsUrl}`);
    tiktokWS = new WebSocket(wsUrl);
    
    tiktokWS.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            if (data.type === 'status') {
                updateTikTokStatusUI(data.connected, data.username, data.respond_all, data.read_comments);
            } else if (data.type === 'log') {
                logTikTokEvent('Hệ thống', data.message);
            } else if (data.type === 'event') {
                handleTikTokLiveEvent(data);
            }
        } catch (e) {
            console.error("Lỗi parse dữ liệu WebSocket TikTok:", e);
        }
    };
    
    tiktokWS.onclose = () => {
        logger("Mất kết nối WebSocket TikTok. Đang thử kết nối lại sau 3 giây...");
        setTimeout(initTikTokWS, 3000);
    };
    
    tiktokWS.onerror = (err) => {
        console.error("Lỗi WebSocket TikTok:", err);
    };
}

function updateTikTokStatusUI(connected, username, respondAll, readComments) {
    const statusBox = document.getElementById('tiktok-status');
    const connectBtn = document.getElementById('tiktok-connect-btn');
    const usernameInput = document.getElementById('tiktok-username');
    const respondAllToggle = document.getElementById('tiktok-respond-all');
    const readCommentsToggle = document.getElementById('tiktok-read-comments');
    
    if (connected) {
        statusBox.innerHTML = `<span style="color:#10b981">🟢 Đang kết nối: ${username}</span>`;
        connectBtn.textContent = 'Ngắt kết nối';
        connectBtn.classList.add('connected');
        if (usernameInput) {
            usernameInput.value = username;
            usernameInput.disabled = true;
        }
        if (respondAllToggle) {
            respondAllToggle.checked = respondAll;
        }
        if (readCommentsToggle) {
            readCommentsToggle.checked = readComments;
        }
    } else {
        statusBox.innerHTML = `⚪ Trạng thái: Chưa kết nối`;
        connectBtn.textContent = 'Kết nối TikTok';
        connectBtn.classList.remove('connected');
        if (usernameInput) {
            usernameInput.disabled = false;
        }
        if (respondAllToggle) {
            respondAllToggle.checked = false;
        }
        if (readCommentsToggle) {
            readCommentsToggle.checked = false;
        }
    }
}

async function toggleTikTokConnection() {
    const connectBtn = document.getElementById('tiktok-connect-btn');
    const isConnected = connectBtn.classList.contains('connected');
    
    if (isConnected) {
        try {
            const response = await fetch('/api/tiktok/disconnect', { method: 'POST' });
            if (response.ok) {
                showToast("Đã gửi yêu cầu ngắt kết nối TikTok.", "success");
            } else {
                throw new Error("Ngắt kết nối thất bại");
            }
        } catch (err) {
            showToast("Không thể ngắt kết nối: " + err.message, "error");
        }
    } else {
        const usernameInput = document.getElementById('tiktok-username');
        const username = usernameInput ? usernameInput.value.trim() : '';
        const respondAllToggle = document.getElementById('tiktok-respond-all');
        const respondAll = respondAllToggle ? respondAllToggle.checked : false;
        const readCommentsToggle = document.getElementById('tiktok-read-comments');
        const readComments = readCommentsToggle ? readCommentsToggle.checked : false;
        
        if (!username) {
            showToast("Vui lòng nhập Username TikTok!", "error");
            return;
        }
        
        try {
            showToast("Đang kết nối tới phòng Live...", "info");
            const response = await fetch('/api/tiktok/connect', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username, respond_all: respondAll, read_comments: readComments })
            });
            
            if (response.ok) {
                showToast("Yêu cầu kết nối TikTok đã được gửi thành công.", "success");
            } else {
                const errorData = await response.json();
                throw new Error(errorData.detail || "Kết nối thất bại");
            }
        } catch (err) {
            showToast("Không thể kết nối TikTok Live: " + err.message, "error");
        }
    }
}

function logTikTokEvent(user, text, response = '', isReadComment = false) {
    const logContainer = document.getElementById('tiktok-events-log');
    if (!logContainer) return;
    
    // Remove empty log state if present
    const emptyState = logContainer.querySelector('.empty-log-state');
    if (emptyState) {
        emptyState.remove();
    }
    
    // Check if we already have a log item for this user and comment to avoid duplicates
    let existingItem = null;
    const items = logContainer.getElementsByClassName('tiktok-event-item');
    for (let i = items.length - 1; i >= 0; i--) {
        const itemUserEl = items[i].querySelector('.event-user');
        const itemTextEl = items[i].querySelector('.event-text');
        if (itemUserEl && itemTextEl) {
            const itemUser = itemUserEl.textContent.trim().replace(/:$/, '');
            const itemText = itemTextEl.textContent.trim();
            if (itemUser === user && itemText === text) {
                existingItem = items[i];
                break;
            }
        }
    }
    
    if (existingItem) {
        // Update response
        let html = `<span class="event-user">${user}:</span> <span class="event-text">${text}</span>`;
        if (response) {
            if (isReadComment) {
                html += `<br><span class="event-response">↳ Đọc cmt: ${response}</span>`;
            } else {
                html += `<br><span class="event-response">↳ AI: ${response}</span>`;
            }
        }
        existingItem.innerHTML = html;
        if (response && user !== 'Hệ thống') {
            if (isReadComment) {
                addChatMessage('assistant', `[Đọc ${user}]: ${response}`);
            } else {
                addChatMessage('assistant', `[Trả lời ${user}]: ${response}`);
            }
        }
        return;
    }
    
    // Limit log size to prevent memory/DOM lag
    while (logContainer.children.length >= 100) {
        logContainer.removeChild(logContainer.firstChild);
    }
    
    const item = document.createElement('div');
    item.className = 'tiktok-event-item';
    
    // Determine if it's a gift or system message to apply special styles
    if (text.includes('🎁') || user === 'Hệ thống') {
        item.classList.add('gift-item');
    }
    
    let html = `<span class="event-user">${user}:</span> <span class="event-text">${text}</span>`;
    if (response) {
        if (isReadComment) {
            html += `<br><span class="event-response">↳ Đọc cmt: ${response}</span>`;
        } else {
            html += `<br><span class="event-response">↳ AI: ${response}</span>`;
        }
    }
    
    item.innerHTML = html;
    logContainer.appendChild(item);
    logContainer.scrollTop = logContainer.scrollHeight;
    
    // Also push to standard chat messages for user visibility and visual feedback
    if (user !== 'Hệ thống') {
        if (response) {
            if (isReadComment) {
                addChatMessage('assistant', `[Đọc ${user}]: ${response}`);
            } else {
                addChatMessage('assistant', `[Trả lời ${user}]: ${response}`);
            }
        } else {
            addChatMessage('user', `[TikTok Live] ${user}: ${text}`);
        }
    }
}

function handleTikTokLiveEvent(data) {
    if (data.text_type === 'comment' || data.text_type === 'read_comment') {
        const isRead = data.text_type === 'read_comment';
        if (data.status === 'received') {
            logTikTokEvent(data.user, data.text, '', isRead);
        } else if (data.status === 'speaking') {
            // Find and update or add new log item with response
            logTikTokEvent(data.user, data.text, data.ai_response, isRead);
        }
    } else if (data.text_type === 'gift') {
        if (data.status === 'received') {
            logTikTokEvent(data.user, `🎁 Tặng quà: ${data.text}`, data.ai_response);
        }
    }
}

