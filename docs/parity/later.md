# After the first release

What VS Code 1.152 (commit 2b340e8) does in the areas of step 5. Paths are under VS Code's `src/vs/`. This comes from
reading its source. Only profiles have been started in BloodCode, and the order is a judgement.

## 1. Profiles

Making, switching, renaming and deleting them works, each with its own settings, shortcuts and extensions.

`platform/userDataProfile/common/userDataProfile.ts` and `workbench/contrib/userDataProfile/`.

- A profile has its own settings, shortcuts, snippets, prompts, tasks, extensions, saved state, tool servers and language
  models. It can take any of these from the default profile instead.
- A folder remembers its profile, and `window.newWindowProfile` names the one for new windows.
- A temporary profile leaves nothing behind.
- Commands: `workbench.profiles.actions.` with `manageProfiles`, `createProfile`, `createFromCurrentProfile`,
  `createTemporaryProfile`, `exportProfile` and `deleteProfile`.
- Tests: `platform/userDataProfile/test/common/`.

This comes before Settings Sync, which also carries the profiles.

## 2. Settings Sync

`platform/userDataSync/common/` and `workbench/contrib/userDataSync/`.

- It carries settings, shortcuts, snippets, prompts, tasks, tool servers, extensions, saved state and profiles.
- Each kind is merged from three versions: this computer's, the store's and the last one that both had. The rules are in
  the `*Merge.ts` files, each with its own tests in `platform/userDataSync/test/common/`. They need no server, so they
  can be ported first.
- `settingsSync.keybindingsPerPlatform` is true. `settingsSync.ignoredSettings` and `settingsSync.ignoredExtensions` are
  empty, but settings that belong to one computer never leave it (`getDefaultIgnoredSettings`).
- The store keeps versions of each kind, and refuses a write that is not based on the newest
  (`userDataSyncStoreService.ts`).

To decide: where BloodCode's store is. A private Git repository of the person's own would need no server. What is stored
must not have passwords or tokens in it.

"Cloud changes" (`workbench/contrib/editSessions/`) carries unsaved and uncommitted work between computers, through the
same kind of store.

## 3. Remote SSH

Open Remote - SSH (`jeanp413.open-remote-ssh`, MIT) is an extension that opens the connection and starts a server on the
other computer. The editor must bring the rest:

- `registerRemoteAuthorityResolver`, by which the extension says how to reach the server
  (`workbench/api/common/extHostExtensionService.ts`, `platform/remote/common/remoteAuthorityResolver.ts`).
- Files, search, terminals, Git and a second extension process on the other computer. VS Code's server for this is in
  `server/node/`, and its source is MIT.
- Which extensions run on which side (`extensionKind`).
- Forwarded ports: `workbench/contrib/remote/browser/tunnelView.ts`, with `remote.autoForwardPorts` true.

Dev containers in step 3 need most of the same parts, so what they build should not assume a container.

## 4. Live Share's replacement

Open Collaboration Tools (`typefox.open-collaboration-tools`, MIT) is an extension. It has not been run. Its needs can be
listed once it has been started in BloodCode, as was done for the must-work extensions.

## 5. Dictation

`workbench/contrib/speech/` and `workbench/contrib/codeEditor/browser/dictation/`.

- Dictation in the text starts with Option-Command-V (`workbench.action.editorDictation.start`), and
  `workbench.action.editorDictation.stop` ends it.
- `accessibility.voice.speechLanguage` sets the language.
- Speaking with the agent is [left out](ai.md#left-out).

The Mac has its own speech recognition, which would send nothing to another service if it runs on the computer. Not
looked into yet.

## 6. Translations

`platform/languagePacks/` and `workbench/contrib/localization/`.

- A language pack is an extension with `contributes.localizations`.
- `workbench.action.configureLocale` chooses the language and `workbench.action.clearLocalePreference` forgets it.
- BloodCode's texts are looked up by their English, and VS Code's packs fill those that are the same as VS Code's
  (`app/pack_words.blood`). Many texts do not go through that table yet, and those that only BloodCode has need a
  translation of their own. Extensions' own translations work.

## 7. Tunnels and the browser version

`platform/remoteTunnel/`, `workbench/contrib/remoteTunnel/`, `server/node/webClientServer.ts`, and `cli/src/tunnels/` at
the top of VS Code's source. Microsoft's tunnels go through its own service. Whether another editor may use that has not
been checked. BloodCode's window is native, so a version for the browser is a second front end, and the largest piece in
this list.

## 8. Organisation policies

`platform/policy/` and `base/common/policy.ts`. A policy fixes the value of a setting, and the person can't change it. On
a Mac it comes from the system's managed preferences. Tests: `platform/policy/test/common/policy.test.ts`.

## 9. Intel Macs, Linux and Windows

The tests already draw BloodCode's window on Linux, so Linux is the nearest. Windows needs its own terminal and file
handling, and WSL waits for it.
