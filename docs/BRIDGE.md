# Local bridge

Run through the launch script normally. Development environment: `STILLFRAME_TOKEN` (64 hex digits), `STILLFRAME_PORT` (defaults to 7462), `STILLFRAME_DATA` (defaults to ~/Movies/Stillframe) and `STILLFRAME_CAPTURE` (Swift helper path). Only the matching loopback host is accepted. JSON API requests require the secret in the `X-Stillframe` header and do not accept third-party origins. POST bodies require `application/json`; send `{}` for operations without options. The token is session-specific, not a permanent credential.

- GET `/api/status`: phase, current project, job states and authorized local media URLs.
- GET `/api/sources`: available displays, windows, microphones and cameras.
- POST `/api/start`: exactly one of `display` and `window`, optional display-relative `region` (x,y,w,h in points), `mic` and `camera` IDs, `systemAudio` bool, `fps` 30 or 60.
- POST `/api/stop`: requests finalization; wait for editing phase.
- GET `/api/projects`, GET `/api/project`, POST `/api/open` with `id`: enumerate, read and select saved projects.
- POST `/api/project`: save a full edited project with `project` and `projectId`. Timing is source-relative. You cannot change recorded assets.
- POST `/api/autozooms`: regenerate click-derived zooms.
- POST `/api/preview`, POST `/api/export`: render a snapshot; job state is polled via status. Export expects `kind: "mp4" | "gif"`. Optional `width`, `height` (even), and `fps`. MP4 also accepts `quality: "draft" | "balanced" | "high"` and `codec: "h264" | "hevc"`; GIF rejects MP4-only settings. Preview uses H.264 draft by default. Completed jobs report `elapsedMs`.
- POST `/api/transcribe`: local Whisper opt-in via `STILLFRAME_WHISPER_MODEL`, only for projects with mic audio. Optional `language` such as `vi` or `auto`; explicit `replace: true` required to overwrite existing captions.
- POST `/api/captions/import` with `srt`: replace captions with UTF-8, source-relative SRT cues.
- POST `/api/captions/export`: save SRT on the edited timeline and return `path`.

Keep the original project private if it records sensitive material: the uncropped source tracks remain in its folder even after editing and export.
- POST `/api/demo`: copy and open the bundled synthetic Fieldnotes project without capturing anything; includes a synthetic avatar track so you can try webcam framing.

- POST `/api/track-mask` with `{index,projectId,anchor?}` analyzes the saved mask in the current project. The optional source-clock anchor defaults to the mask start. The current session retains verified tracking results after success; transaction failures preserve the prior project. Check status.tracking and review the rendered draft. An untracked editable source is never represented as redacted.
