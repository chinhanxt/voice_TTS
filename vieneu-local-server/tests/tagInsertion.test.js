const assert = require("node:assert/strict");
const test = require("node:test");

const { applySlashTag } = require("../static/tagInsertion.js");

test("emotion tags replace slash at the caret", () => {
  const result = applySlashTag({
    text: "Anh / nhìn cô.",
    slashIndex: 4,
    selectionStart: 5,
    tag: "[cười]",
    tagType: "effect",
  });

  assert.equal(result.text, "Anh [cười] nhìn cô.");
  assert.equal(result.selectionStart, 10);
});

test("style tags move to the start of the current line", () => {
  const text = "Hôm nay anh làm gì?\nĐêm đó, /cô nghe tiếng gõ cửa.";
  const slashIndex = text.indexOf("/");
  const result = applySlashTag({
    text,
    slashIndex,
    selectionStart: slashIndex + 1,
    tag: "[storytelling]",
    tagType: "style",
  });

  assert.equal(result.text, "Hôm nay anh làm gì?\n[storytelling] Đêm đó, cô nghe tiếng gõ cửa.");
  assert.equal(result.selectionStart, text.indexOf("\n") + 1 + "[storytelling] ".length);
});
