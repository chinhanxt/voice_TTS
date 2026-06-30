(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.TagInsertion = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  const STYLE_TAG_RE = /^\s*\[(natural|storytelling)\]\s*/i;

  function applySlashTag({ text, slashIndex, selectionStart, tag, tagType }) {
    const replaceEnd = Math.max(selectionStart, slashIndex + 1);
    const cleanedText = text.slice(0, slashIndex) + text.slice(replaceEnd);

    if (tagType !== "style") {
      const nextText = text.slice(0, slashIndex) + tag + text.slice(replaceEnd);
      const cursor = slashIndex + tag.length;
      return { text: nextText, selectionStart: cursor, selectionEnd: cursor };
    }

    const lineStart = cleanedText.lastIndexOf("\n", Math.max(0, slashIndex - 1)) + 1;
    const beforeLine = cleanedText.slice(0, lineStart);
    const lineAndAfter = cleanedText.slice(lineStart).replace(STYLE_TAG_RE, "");
    const prefix = `${tag} `;
    const cursor = lineStart + prefix.length;

    return {
      text: beforeLine + prefix + lineAndAfter,
      selectionStart: cursor,
      selectionEnd: cursor,
    };
  }

  return { applySlashTag };
});
