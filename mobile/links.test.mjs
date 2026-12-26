import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const read = path => readFileSync(new URL(path, import.meta.url), "utf8");
const catalog = read("../site/public/quick/courses.js") + "\n" + read("../site/public/quick/race.js");

// Execute the JavaScript sent by each host against the packaged race catalog.
// quickLink opens a confirmation even for invalid queries, so suppress them before dispatch.
for (const path of ["ios/Race.swift", "android/src/main/java/agency/ziplyne/tayelet/RaceActivity.java"]) {
  test(path + " delivers only playable shared races", () => {
    const body = read(path).match(/"""([\s\S]*?window\.quickLink\(query\);[\s\S]*?)"""/)[1];
    const script = path.endsWith(".java") ? body + "query)" : "(() => {" + body + "})()";
    const calls = [];
    const context = vm.createContext({ URLSearchParams, window: { quickLink: q => calls.push(q) } });
    const [courses, rides] = vm.runInContext(catalog + "\n[courses.length, rides.length]", context);
    const accepted = ["course=4&ride=13", "course=0", "ride=%30", "racer=1",
      "course=99&ride=0", `course=${courses - 1}&ride=${rides - 1}`];
    for (const query of [...accepted, "", "other=1", "ride=", "course=-1", "ride=1.5",
      "course=1e0", "course=999", "ride=99&ride=0", `course=${courses}&ride=${rides}`]) {
      context.query = query;
      vm.runInContext(script, context);
    }
    assert.deepEqual(calls, accepted);
  });
}
