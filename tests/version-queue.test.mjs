import test from "node:test";
import assert from "node:assert/strict";
import { createVersionQueue } from "../front-end-template-1-master/src/api/versionQueue.mjs";

test("合并刷新期间到达的版本，忽略过期通知", async () => {
  const seen = [];
  const queue = createVersionQueue(async v => seen.push(v), assert.fail);
  const work = queue.change(1);
  queue.change(2);
  queue.change(4);
  await work;
  await queue.change(3);
  assert.deepEqual(seen, [1, 4]);
});

test("旧刷新失败时继续处理最新版本", async () => {
  const seen = [];
  const queue = createVersionQueue(async v => {
    seen.push(v);
    if (v === 1) throw Error();
  }, () => {});
  const work = queue.change(1);
  queue.change(2);
  await work;
  assert.deepEqual(seen, [1, 2]);
  assert.equal(queue.needsSync(), false);
});

test("失败版本可重试，取消订阅后忽略迟到的通知", async () => {
  let attempts = 0;
  const queue = createVersionQueue(async () => {
    if (++attempts === 2) throw Error();
  }, () => {});
  await queue.change(1);
  await queue.change(2);
  assert.equal(queue.needsSync(), true);
  await queue.change(2);
  assert.equal(queue.needsSync(), false);
  queue.close();
  await queue.change(3);
  assert.equal(attempts, 3);
});
