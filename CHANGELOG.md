# Changelog

## Version 1

- Added `cab` to a tone (section 15.2): the impulse response of a speaker cabinet (`wav`), under `rig/`, applied after
  the amplifier, for captures that do not include one. Optional and ignorable by older readers, so there is no new
  version. Added it to the examples `rig` and `rig-file.json`, and two invalid cases.

- Added rigs and tone changes (section 15). `rigs` in the manifest holds guitar sounds: tones with a `role` (`clean`,
  `rhythm`, `lead`), an amplifier capture under `rig/` (`nam`) and the effects before and after it, with the effect
  types and their parameters defined. `toneChanges` on a score says at which bar to change role. A rig file (`.mrig`,
  `rig.json` plus captures, `schema/rig.schema.json`) shares a rig without a song. Optional and ignorable by older
  readers, so there is no new version. Added the examples `rig` and `rig-file.json` and eight invalid cases.

- Added `provenance` (section 6.5): an optional object that says how a score, a recording, a stem or a source came to be, with
  `method` (an open vocabulary: `supplied`, `downloaded`, `service`, `generated`, `converted`, `authored`, `recorded`, `embedded`),
  `tool`, `service`, `date` and `note`. It is informational: a reader changes nothing, rejects nothing and makes no network
  request because of it. It has no field for a web address, and a writer must not put an address or a credential in it. A stem
  that software split from a mix SHOULD say `method: "generated"` and its `tool`, so that generated stems can be told from
  stems that a person provided (section 8). Writers SHOULD write it for what software made and for files they add (section
  11). Optional and ignorable by older readers, so there is no new version. Added the example `provenance` and five invalid
  cases.

- Changed how stems are kept (section 8): the stems of a mix are now its **stem layer**, a `stems` array inside the recording
  they were split from, instead of recordings of their own with `stemOf`. `stemOf` is removed. A stem has an `id`, an optional
  `label` and `stem` (`instrument`, `track`, `trackName`) and its `sources`; it has no `sync`, `beats` or `syncFrom` and uses
  the sync points and the beat file of the recording that holds it. The link to the mix, and through it to its YouTube video or
  other sources, is the nesting. `stemsComplete` stays on the mix and now requires `stems`. A recording with
  `stemsComplete: true` is played by a reader that supports stems as its stems together, with its own `sources` as the full mix,
  so the stems are the default without a list-order rule (section 7, "Default recording"); a reader that does not support
  stems plays the mix. Stems that have no mix in the file, or are not aligned with it, stay recordings with `role: "stem"`.
  `without` names a stem of any recording. Stem ids share one namespace with recording ids. The `stems` example and the `beats`
  example use the new form, and the invalid cases for `stemOf` are replaced by cases for `stems`.

- Added a number form of sync points (section 9.1, "Bar times"). For `anchorType` `bar`, `points` MAY be an array of bare
  numbers: the start of each played bar in seconds, as a service that publishes one time per bar returns them. The n-th number
  is the start of the n-th played bar, a list may be shorter than the score (it covers the first bars) and a longer list is
  ignored. It is another shape of `points`, so the sync file stays at `version` 1 and the manifest `version` is unchanged.
  A reader that predates it finds points that are not objects and skips that sync file like any it cannot read (section 10,
  rule 8); the pack still opens. The form needs the order that bars are played in, so section 9.1 now defines **played
  bars**: repeat regions play their count in total passes, alternate endings play on their passes, and jumps are not
  expanded (a list of bar times is not used on a score that has them, nor on a MusicXML, MuseScore or alphaTex score that has
  repeat markers). Also added the optional sync fields `revisionId` and `videoId` (provenance only, section 9). Added the
  example `bar-times` and five invalid cases.

- Added `origin` to a score (section 6, section 6.4): a name for where the score came from, such as a publisher, a service or an
  author. Scores of one file with the same `origin` are a set, and a reader MAY show a set as one entry that lets the user
  switch between its scores inside the song, instead of one row for each. A score with no `origin` stands alone. It is
  display only: it changes nothing about the primary score, sync, track links or `scoreTracks`, and each score keeps its
  own sync. A reader that switches scores while a recording plays SHOULD keep the playback position. Optional and ignorable by
  older readers, so there is no new version. Added the example `origin` and two invalid cases (an empty and a non-string
  `origin`).

- Added the directory form (section 3.2): a pack can be a directory whose files are the entries of the archive, with the same
  names and bytes, so a store that holds files separately (a folder, a cloud drive, object storage) can change one entry
  without rewriting a ZIP archive and can serve one file on its own. It is the same pack as the `.mpak` file with the same
  entries, and packing and unpacking change no bytes. A writer writes every new or changed file first and `manifest.json` last,
  and in this form MUST write `size` and `entries` (section 4, "Integrity") so that a half-written pack can be told
  from a finished one; a reader needs no listing, does not follow symbolic links, and re-reads once when a file differs
  from the manifest. Section 12 gets a rule for directories. No change to the manifest, so no new version.

- Added integrity data (section 4, "Integrity"). A score and a `file` audio source can carry `size`, the size of the file in
  bytes, next to `sha256`. A new manifest field `entries` maps an archive path to `{ size, sha256 }` for the entries that the
  manifest names by path only, the sync files and the beat files. A reader SHOULD warn on a mismatch and MAY skip a sync or
  beat file that fails; it MUST NOT take a limit from a manifest `size`, which stays untrusted. A writer SHOULD write them and
  MUST keep them true when it changes a file. All of it is optional and ignorable by older readers, so there is no new
  version. This lets a tool that keeps a pack's entries as separate files tell a complete file from a half-written one.
  Added the invalid cases for a bad `size` and a bad `entries` item.

- Added the manifest field `id` (section 4, "Pack identity"): the identity of a pack, kept when the pack is edited, copied
  or moved. 1 to 64 of `A-Z a-z 0-9 _ -`, a lowercase UUID for new packs (version 4, or version 5 when derived from the score). A writer keeps the `id` of a pack it edits
  or copies for the same song and writes a new one for a different song, and a reader MAY treat two files with the same `id`
  as one song and merge them (section 6.2). A tool that gives an `id` to a file without one SHOULD derive it as a UUID version 5 of the primary
  score's `sha256`, in a fixed namespace, so that two tools agree. It says nothing about authorship or trust. Optional and ignorable by older readers, so there is no new
  version. Added the example `enriched` with an `id` and two invalid cases.

- Clarified the difference between a beat file and sync (section 7, "Beat file"; section 9). Added a table that compares
  them and says what a reader can offer for each combination of the two, and when a beat file matters most (scores with
  no beat structure of their own, and recordings with no synced score). The Playback profile now lists beat files. No
  change to the format.

- Added `without` to a recording (section 8, "Backing tracks and stems"): the ids of the stems whose parts the recording's
  audio lacks. A reader MAY play the recording together with any of those stems, so a backing track that lacks two
  guitar parts can be played with one of them added back, with no full mix in the file. A listed stem must be time-aligned
  with the recording at offset 0. Ignorable by older readers.

- Added the beat file. A recording can name one in `beats` (a file under `beats/`): the beats of the recording on its
  timeline, each optionally marked as a downbeat, and optional named `sections`. It describes the recording alone, so it
  names no score and is not sync, and a reader must not derive sync points or bar numbers from it. It is inherited through
  `syncFrom` (shifted by `syncOffsetMs`) and `stemOf`. Added the optional song fields `genre` and
  `publisher`. All additions are optional and ignorable by older readers. Added the schema `schema/beats.schema.json`
  and the example `beats`.

- Added `scoreTracks` to a recording (section 7, "Tracks in a recording"). It maps a score `id` to `omits` or `only`, the
  indexes of the score's tracks that are missing from the audio or the only ones in it, so a reader can mute them for a
  backing track or a solo. An optional `names` list holds the tracks' names as a check: if a name differs from the track at
  its index, the reader ignores the entry. Section 11 now says that a writer that changes a score's tracks updates or
  removes `scoreTracks`. Added the defined roles `alternate` and `solo`. A writer no longer has to call an alternate
  version of the song `original` or keep the track list in an `x-` field. Both additions are ignorable by older readers.

- Clarified that two recordings can share a source (section 7, "One source in several recordings"). A writer that has
  several sets of sync points for one video or audio file lists one recording for each set, and a reader keeps them all
  when it merges files. Section 6.2 no longer calls such recordings "the same recording": they are duplicates only when
  their sync points are identical. Added the example `alternate-sync`.

- Added the score format `alphatex` (alphaTex, `.atex`). It uses the `bar` anchor, and section 9.1 defines its bar list: the
  master bars of the source, counted over all staves, with printed bar numbers ignored and repeats not expanded. A score of
  this format MUST be UTF-8, and a reader ignores any `\sync` points inside the file in favour of the sync file.

- Added "Changing a score" to section 11. A writer that replaces or edits a score file in an existing pack must update its
  `sha256` and must either confirm that the sync points still apply or remove them, and the same holds for an alternate.
  A reader or editor that stores sync points outside the file should key them by the score's `sha256`.

- A file can now hold several scores. The manifest field `score` is replaced by the array `scores`, and the first item is the
  primary score. Each score has an `id`, and may have a `label`. Sync is kept per score and recording: a recording's `sync`
  is now a map from a score `id` to a sync file path, and a sync file has a `score` field next to `recording`. Resolution
  through `syncFrom` and `stemOf` runs for one score at a time, so a recording can have its own file for one score and share
  another's points. `syncOffsetMs` may now appear together with `sync`, and applies to the scores that have no entry. An
  `embedded` source can name the score that holds its audio (`score`, default the primary), and stem track links count the
  primary score's tracks. Alternates (section 6.3) stay as the way for a score to reuse another score's sync points, and
  are now listed in the `alternates` array of the score they derive from. Section 6.2, on variations, is replaced by
  "Several scores".

- Replaced `score.tuning` with `score.instruments`. A score can now be for several instruments, each with its own `name`,
  `tuning`, and `capo`, all optional. It is still informational and used only when the score file does not carry the
  information. Tunings are no longer required to be lowest string first, so re-entrant tunings fit.

- Added alternate scores (section 6.3). The manifest's optional `alternates` array lists scores that are derived from the
  main score and keep its structure, such as an easy arrangement or a MusicXML export. The main score's sync points apply
  to them unchanged, so they must have the same anchor type and line up with it. Each alternate has its own `sha256`,
  and `stem.track` links are not applied to alternates.

- Added section 13.1, Extensions. It covers `x-` fields on any object, `x-<name>/` directories in the archive, own values
  in open vocabularies, and the rule that an extension never changes a defined field and is always safe to ignore.

- Removed `defaultRecording`. The first recording in `recordings` is the default, so a writer orders the list.

- Renamed "tab" to "score" throughout. The manifest field `tab` is now `score`, the archive directory `tab/` is now
  `score/`, and the reference code uses `score`, `externalScore` and `scoreEntry`. The one remaining use of "tab" is
  "ASCII tab", the plain-text notation.

- Removed the "Open questions" section and settled each one. Interpolation between anchors stays optional. The tab stays
  required. `stem.track` stays a single index (a stem that mixes tracks has none). Bar and track indices are stable
  because the tab file is stored untouched and pinned by `sha256`.

- Renamed the format from Multi-Track Tab (`.mtab`) to Music Pack (`.mpak`). The manifest marker is now `"format": "mpak"`, the
  media type is `application/vnd.mpak+zip`, the schema ids are `urn:mpak:schema:...`, and the reference code uses `Mpak`
  names (`openMpak`, `MpakError`, `bin/mpak.js`). The name no longer says "tab" because the tab can now be any notation.

- Added tab formats for general notation: `musicxml`, `mxl`, `mscz`, `midi`, and `abc`. `musicxml`, `mxl`, and `mscz` use
  the `bar` anchor (section 9.1 now defines the bar list for each format), `abc` uses `text`, and `midi` uses a new
  `tick` anchor (section 9.4). Track links are ignored for `abc`, as for `pdf` and `txt`.

- Removed the `mimetype` entry. It was borrowed from EPUB and OpenDocument so that byte-sniffing tools could identify the
  file, but nothing used it, and macOS Archive Utility refuses to expand a ZIP whose first entry is `mimetype`. A file is
  now recognised by its extension and by `manifest.json`. Writers no longer write the entry, there is no rule on entry
  order, and a reader ignores a `mimetype` entry in an older file. `isMpakBytes` is removed from the reference code.

- First release: ZIP container, manifest, song metadata (all optional), tab, recordings with several sources,
  stems, and sync anchors for Guitar Pro (`bar`), PDF (`pdf`), and text (`text`) tabs.
- Added `reference/js`: a reference reader, writer, validator, and command-line tool, with container and security tests.
- Added CI (`.github/workflows/ci.yml`).
- A `url` source may use `http` or `https` (it was `https` only). Readers SHOULD warn before loading an `http` source.
- Rewrote the specification text for clarity. No rules changed, except two clarifications: sync points MUST be sorted,
  and a reader MUST NOT depend on entry order.
- Added `syncOffsetMs` on a recording, so a recording can share another's sync points with a time offset (for example a
  backing track with a count-in). Clarified sync resolution, how `stemOf` and an own `sync` interact, and that a sync
  file belongs to one recording.
- Added the `embedded` recording source (audio inside a `gp` tab file), and section 3.1 on large files and streaming
  (ZIP64, reading by range, no hashing of audio to open a file).
- `x` and `y` on a `pdf` point and `col` on a `text` point are now optional (a page anchor and a block anchor), and
  `pdf` and `text` points may jump backward in position to mean a repeat. `bar` points still may not.
- Split `reference/js` into a portable core (`src/core`, no Node dependency, reads through a ByteSource) and a Node shell
  (`src/node`). Ajv is now a development dependency, used only to check the hand-written validator against the schemas.
- Added section 6.1 on multi-song PDFs (`tab.startPage`, `tab.endPage`, and `tab.externalPath` for a shared book PDF outside
  the archive) and section 6.2 on one tab per file and variations.
- Added `song.ids.musicbrainz.releaseGroup`, made octave numbers optional in `tab.tuning`, clarified that enrichment prepends
  a `file` source before the source it was made from, and allowed readers to fall back to a `gp` file's own sync points for
  an `embedded` source when the `.mpak` file has no sync points for that recording.
