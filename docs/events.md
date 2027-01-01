# Events that start an agent's turn

A tool server can tell of things as they happen: a mail came in, a build failed, a ticket changed. BloodCode can listen for them and give each one
to an agent as a new prompt. This is the extension [Events](https://modelcontextprotocol.io/extensions/events/overview) of MCP
(`io.modelcontextprotocol/events`, in beta).

Few agents support events themselves, so BloodCode subscribes, with a connection of its own. That works with every agent. An agent that subscribes by
itself as well gets such an event twice, so use only one of the two.

## Subscribe

1. Put the tool server into `.vscode/mcp.json`, `.mcp.json` or your own `~/.config/bloodcode/mcp.json`, as for an agent.
2. Run "Agent: Subscribe to Events..." and choose the server, the event, and what the server wants to know, such as which mailbox.
3. Write what the agent should do each time.
4. A card shows the server with its command or address, the event, the agent and your message. Nothing is subscribed to before you press Subscribe.

## Sign in

A server on the web can want a sign-in. Then BloodCode asks you while you choose the event, and shows the whole name of the site that will open in your
browser. "MCP: Sign In to a Tool Server..." does the same at any time, and "MCP: Sign Out of a Tool Server..." forgets it.

- Only you can start a sign-in. A folder's files can't, and agents can't, also with "Agent: Never Ask" on.
- The key goes only to the exact address that it was made for, never along a redirect, and only over https or to your own computer.
- The page has to be on the site that gives out the keys and says where they go. So no server can show you the page of another site and get the key for it. A sign-in that is spread over several sites in another way does not work.
- To find out how to sign in, BloodCode asks the server, and the addresses that the server names, before it asks you. Nothing secret goes along.
- The key is in the macOS keychain. Agents don't get to see it. BloodCode renews it by itself, and asks you again only when the server wants that.
- An agent uses such a server through BloodCode and never gets the key. Other programs that run as you could still use the server's tools that way while BloodCode is open, without the agent's card, but can't read the key there.
- Signing out removes the key from your computer. To end the sign-in at the server too, use the server's own page.
- This works with servers that let programs register by themselves (dynamic client registration) and that protect the sign-in with PKCE. For others, put a key into the server's `headers` in `mcp.json`. A server with an `Authorization` header there is never asked for a sign-in.

## Look after them

The row above the prompt says how many events BloodCode listens for. "Show" lists them, and there you pause, resume or remove one.
"Agent: Pause All Events" and "Agent: Resume All Events" are for all at once. Stop during a turn that an event started pauses all, too.

## What is safe about it

- A folder's files can name a server, but they can't subscribe to anything. When a server's entry changes, its subscriptions stop until you have seen the new one.
- After a restart, servers start by themselves only in a folder that you trust. Anywhere else they wait for Resume.
- An event is text from outside. The agent gets it marked as data, and the chat shows the event, its server and the start of its data.
- Such a turn has no more rights than any other. Commands and tools ask as usual. An agent that is set to run everything without asking gets no events.
- "Agent: Never Ask" covers events, too. While it is on, events start turns whose commands run without a card, and an agent can subscribe by itself. Only a folder's own tool server still asks before its first start. A notice says when an event started a turn, unless notices are silent, and the list of subscriptions shows which agent asked for one.
- In a mode where the agent decides by itself what needs a question, such as Claude's `auto`, commands of such a turn can run without a card, as in any other turn. Choose a mode that asks if events from strangers can reach the agent.
- An agent in a container gets no events, because nothing from outside reaches it.
- An agent can ask for a subscription with the `window` tool. You get the same card, which says that the agent asked.

## When an event waits

Events wait while the agent works, while a card or a question is open, for a minute after you last touched a message you have begun, and during a stress timeout.
What piled up goes together in one turn, up to 20 events or 32 KB. After a restart the agent may first ask about its own tool servers, as always. There are 30 seconds between two such turns, and at most 12 in an hour.
`bloodcode.agent.eventTurnsPerHour` in your own settings changes that number. A folder's settings can't.

BloodCode keeps its place, so after a restart it goes on where it was, for up to a day. An event that comes twice is dropped. When the server
can't go on from there, or more than 100 events wait, you and the agent are told that some are missing.

## Limits

- The server has to offer the extension, and events by push or poll. The extension is made for revision 2026-07-28 of MCP, but a server that offers it in an older revision works, too. Webhooks need a public address, which an editor does not have.
- Some servers end each stream after a while, or something on the way holds it back until it ends. BloodCode opens it again where it was, and asks at intervals instead when the server allows that.
- One window for each folder listens.
- Values for an `input` of a server are not saved, so such a server waits for Resume after a restart.
