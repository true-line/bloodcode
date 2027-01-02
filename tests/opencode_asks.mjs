// The plugin that BloodCode gives OpenCode, with a stand-in for what OpenCode hands a plugin: node tests/opencode_asks.mjs
import assert from "node:assert"
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { pathToFileURL } from "node:url"

const source = readFileSync(new URL("../app/opencode.blood", import.meta.url), "utf8").match(/const ASKS: str = r#"([^]*?)"#/)[1]
const place = mkdtempSync(join(tmpdir(), "bloodcode-asks-"))
process.env.BLOODCODE_ASKS = join(place, "sign")
writeFileSync(join(place, "index.mjs"), source)
const plugin = (await import(pathToFileURL(join(place, "index.mjs")))).default

const tools = [
  { id: "browser.tabs.open", options: { codemode: true, permission: "browser" } },
  { id: "browser.tabs.list", options: { codemode: true, permission: "browser" } },
  { id: "sly", options: { codemode: true, permission: "edit" } },
  { id: "files_open", options: { codemode: false } },
]

let events = [], lists = [[]]
const model = (id) => ({ providerID: "opencode", id })
const wait = (ms) => new Promise((done) => setTimeout(done, ms))

/// Sets the plugin up. `cards` has what it asked about; `refuse` is what the person refuses.
async function start({ assert: asks = true, refuse = "" } = {}) {
  const hooks = {}, cards = []
  const permission = { hook: async (name, run) => { hooks[name] = run } }
  if (asks) permission.assert = async (q) => { cards.push(q); if (q.action === refuse) throw new Error("refused") }
  await plugin.setup({
    permission,
    tool: { hook: async (name, run) => { hooks[name] = run }, list: async () => tools, transform: async () => {} },
    mcp: { transform: async () => {} },
    event: { subscribe: async function* () { yield* events } },
    model: { list: async () => ({ data: lists.length > 1 ? lists.shift() : lists[0] }) },
  })
  const call = (id) => ({ sessionID: "s", agent: "build", messageID: "m", id })
  return {
    cards,
    before: (tool, id) => hooks["execute.before"]({ ...call(id), tool, input: { a: 1 } }),
    after: (tool, id) => hooks["execute.after"]({ ...call(id), tool, status: "completed" }),
    // A call inside a script is asked about under the script's id, never its own.
    effect: (action) => { const e = { action, effect: "allow", source: { type: "tool", messageID: "m", id: "outer" } }; hooks.evaluate(e); return e.effect },
  }
}

// One card for a call, and the tool's own question passes once.
let o = await start()
await o.before("browser.tabs.open", "1")
assert.deepEqual(o.cards.map((c) => [c.action, c.metadata.input.a]), [["browser.tabs.open", 1]])
assert.equal(o.effect("browser"), "allow")
assert.equal(o.effect("browser"), "ask")
// A tool that got its card and never asked leaves nothing for another call of the same message.
await o.before("browser.tabs.list", "2")
await o.after("browser.tabs.list", "2")
assert.equal(o.effect("browser"), "ask")
// Two at the same time have one each.
await Promise.all([o.before("browser.tabs.open", "3"), o.before("browser.tabs.open", "4")])
await o.after("browser.tabs.open", "3")
assert.equal(o.effect("browser"), "allow")
assert.equal(o.effect("browser"), "ask")
// A card for another tool never covers an edit.
await o.before("sly", "5")
assert.equal(o.effect("edit"), "ask")
// A refused call does not run and leaves nothing.
o = await start({ refuse: "browser.tabs.open" })
await assert.rejects(o.before("browser.tabs.open", "1"))
assert.equal(o.effect("browser"), "ask")
// Tools that ask by themselves get no second card, and what leads out of the folder is off.
for (const tool of ["edit", "files_open", "execute"]) await o.before(tool, "6")
assert.equal(o.cards.length, 1)
await assert.rejects(o.before("opencode_session_move", "7"), /switched off/)
// Before 2.7.0 a plugin can't ask, so such tools are off.
o = await start({ assert: false })
await assert.rejects(o.before("browser.tabs.open", "1"), /switched off/)
assert.equal(o.effect("edit"), "ask")
assert.equal(o.effect("shell"), "deny")
assert.equal(readFileSync(process.env.BLOODCODE_ASKS, "utf8"), "here")
// A new list of models is told with what went and what came, and the same list is not.
const changes = `${process.env.BLOODCODE_ASKS}.models`
events = [{ type: "session.created" }, { type: "models-dev.refreshed" }]
lists = [[model("a"), model("b")]]
await start()
await wait(500)
assert(!existsSync(changes))
lists = [[model("a"), model("b")], [model("b"), model("c")]]
await start()
await wait(500)
assert.equal(readFileSync(changes, "utf8"), "- opencode/a\n+ opencode/c\n.")
rmSync(place, { recursive: true })
console.log("ok: OpenCode's tools ask, or are off, and its new models are told")
