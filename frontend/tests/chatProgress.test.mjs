import test from "node:test";
import assert from "node:assert/strict";
import { readChatStream } from "../src/chatProgress.mjs";

const event = (type, value = {}) => "data: " + JSON.stringify({type, ...value}) + "\r\n\r\n";
const bytes = text => new TextEncoder().encode(text);
const stream = text => new ReadableStream({
  start(controller) {
    for (const byte of bytes(text)) controller.enqueue(Uint8Array.of(byte));
    controller.close();
  },
});

test("merges chunked progress with an Arabic answer and ignores unrecognized status", async () => {
  const stages = [];
  const answer = await readChatStream(stream(
    ": heartbeat\n\n" + event("progress", {stage:"catalog"}) + event("progress", {stage:"imaginary_store"}) +
    event("progress", {stage:"comparing"}) + event("answer", {answer:{reply:"سوقي لقى المنتج"}})),
    value => stages.push(value));
  assert.deepEqual(stages, ["catalog","comparing"]);
  assert.equal(answer.reply, "سوقي لقى المنتج");
});

test("failed or truncated streams don't fabricate an answer", async () => {
  await assert.rejects(readChatStream(stream(event("error", {detail:"Not configured"})), () => {}), /Not configured/);
  await assert.rejects(readChatStream(stream(event("progress", {stage:"catalog"})), () => {}), /interrupted/);
});
