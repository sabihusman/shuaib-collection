# Phase 1 plan: upload pipeline (draft, awaiting owner approval)

Source brief: `docs/brief.md` (owner's words, redacted copy).
Status: plan only. No code until the owner answers the open picks below (A, C).

## 1. Stack (all new dependencies need owner approval)

| Part | Choice | Why |
|---|---|---|
| Public site (Phase 2) | Custom Shopify theme; Shopify handles auth, payments, shipping, hosting | Owner pick 2026-12-18 "Switch to Shopify". |
| Upload page | One static HTML page served by the backend | No separate web app; Vercel dropped. |
| Publishing | Shopify Admin API (GraphQL): accepted photo becomes a draft product | Approval happens in Shopify admin. |
| Backend | Python 3.12 + FastAPI on the Hetzner server, in Docker | Best image tooling; one small service. |
| Image maths | Pillow (+ ImageCms), NumPy, OpenCV (headless) | ICC conversion, measurement, perspective warp. |
| AI | Google Gemini Flash-class model via `google-genai`, structured JSON output | Brief. Exact model id confirmed at build time. |
| Queue state | SQLite file next to the image store | No extra service. |
| Storage | Server filesystem: `originals/` (write-once), `processed/`, `rejected/` | Brief. Originals never modified or deleted. |
| HTTPS | Caddy reverse proxy on the server | Free automatic certificates. |

Proposed new dependencies (approve or strike): fastapi, uvicorn, python-multipart, pillow, numpy,
opencv-python-headless, google-genai, httpx (Shopify API calls). Caddy runs as its own container.
Paid services: Gemini API, Shopify plan (owner pick).

Upload goes straight from the phone to the Hetzner backend (phone photos are often 5-12 MB).

## 2. Pipeline, step by step

1. Receive file. Save original byte-for-byte to `originals/<id>.<ext>` before anything else.
2. Colour: open with Pillow, apply EXIF orientation, convert through the embedded ICC profile
   (or assume sRGB when none) to sRGB. All later work is on this sRGB copy.
3. Gemini: send a downscaled copy (long edge ~1600 px) with the owner's assessment prompt,
   unchanged. Require the JSON schema. Validate every field; malformed answer = one retry, then reject
   as "bad angle or clutter".
4. Hard rejects (any one): `painting_found` false, `corner_confidence` < 0.6, `painting_cut_off`,
   `glare` severe, blur (Gemini `sharpness` < 4 OR code Laplacian-variance below threshold).
5. Corners: Gemini corners (0-1000 scale) mapped to pixels, then refined in code by snapping each to
   the strongest nearby edge corner (OpenCV, small search window). Gemini guesses, code measures.
6. Crop: perspective warp to a straight rectangle; output size from the measured side lengths.
   Long edge < 1200 px = reject "too far". Resize to 1600 px long edge when larger.
7. Measure the four settings (section 3), apply the 10% rule (section 4).
8. Save processed JPEG, quality 92, sRGB ICC profile embedded. Verify the saved file carries the
   profile; fail closed if not.
9. Accepted → Shopify draft product with the processed image, plus a review page on the backend.
   Rejected → one retake sentence. Shuaib sees only one of the two.

Retake sentence: the owner's fixed sentences, picked by `worst_issue` in code. Gemini's own
`retake_guidance` is stored for the admin view, not shown, so tone never drifts.

## 3. Calibration finding: the brief's measurements reject the approved paintings

The brief measures each setting against fixed targets (gray-world white balance, mean brightness,
contrast spread, saturation range). Run on the 16 approved display copies (already-correct images),
those targets say 11 of 16 need over 10% change on 3+ settings and would be rejected:

| Painting | WB % | Bright % | Contrast % | Vibrancy % | Settings >10% |
|---|---|---|---|---|---|
| The Forest Stream | 4.7 | 36.6 | 9.4 | 30.8 | 2 |
| The Palm Pond | 9.1 | 15.2 | 7.0 | 0.0 | 1 |
| The Hidden Deer | 4.2 | 35.7 | 38.6 | 168.9 | 3 reject |
| Drifters | 344.7 | 31.8 | 13.3 | 38.6 | 4 reject |
| The Old Bridge at Night | 11.8 | 82.3 | 30.1 | 40.1 | 4 reject |
| Snowfall on a Quiet Street | 16.2 | 16.2 | 64.7 | 0.0 | 3 reject |
| The Frozen Pond | 28.3 | 36.4 | 46.8 | 0.0 | 3 reject |
| The Red Rose | 30.7 | 11.4 | 19.0 | 0.0 | 3 reject |
| Bells in the Shade | 31.2 | 20.9 | 20.8 | 0.0 | 3 reject |
| The Final Bend | 40.9 | 27.4 | 17.1 | 0.0 | 3 reject |
| White Horses over the Stone Wall | 29.2 | 27.5 | 20.6 | 0.0 | 3 reject |
| The White Horse | 18.1 | 1.9 | 3.0 | 0.0 | 1 |
| The Vortex | 32.0 | 60.5 | 23.0 | 0.0 | 3 reject |
| Riverbed | 2.8 | 1.8 | 11.5 | 63.7 | 2 |
| The Cat on the Piano | 19.8 | 43.4 | 5.3 | 0.0 | 2 |
| Stillness | 39.1 | 15.3 | 15.1 | 0.0 | 3 reject |

Targets used: mean luma 118/255, 2-98 percentile spread 80%, mean saturation 0.25-0.55.
Cause: fixed targets measure the painting, not the photo. A blue nocturne is "too dark and too blue"
by design. Worse, the accepted ones would be pushed up to 10% toward gray, which is the dulling the
brief forbids.

Decided (owner pick B, 2026-12-18): measure the photo's error, not the painting's character.
- White balance: gray-world on a ring of wall/frame just outside the corners, not on the canvas.
  If the ring is itself strongly coloured (or too small), make no white-balance change.
- Brightness and contrast: measure faults, not distance from a target: highlight clipping, lifted
  black point (haze/glare), and underexposure judged by Gemini's `exposure` plus the ring's luminance.
- Vibrancy: only restore saturation lost to haze, in proportion to the black-point fix; else none.
- Acceptance test for the targets: the 16 approved paintings, passed through the pipeline as if
  uploaded, must all accept with every change at or under 10%, and a near-zero change on each.

## 4. Enforcing the 10% cap (both versions)

- Each setting computes a raw needed change as a percentage (WB: largest channel gain away from 1;
  brightness/contrast/vibrancy: multiplier away from 1).
- Count settings with raw need > 10%. Count ≥ 3 → reject (retake sentence from Gemini `worst_issue`,
  falling back to the worst measured setting).
- Otherwise clamp each to ±10% and apply in one pass on float pixels in linear light, then encode
  to sRGB. One function owns the clamp; a unit test asserts no output setting exceeds 10%.
- The admin view stores raw need, applied value and clamp flag per setting.

## 5. Admin view (admins only)

Approval happens in Shopify admin; no custom admin app.
- Each accepted photo becomes a draft product: processed image, working title, and a link to its
  review page.
- Review page (served by the backend, behind a login): original, processed crop, measurement table
  (raw need, applied, clamped), Gemini JSON.
- Approve = publish the draft in Shopify. Reject = delete the draft (the original stays on the server).
- Room = Shopify collection (the six rooms from `assets/paintings.json`). Not-for-sale paintings show
  "Enquire" instead of a price.
- Shopify Admin API token lives only in the backend env file on Hetzner.

Shuaib's upload page has no login. It is protected by a long secret link (bookmarked on his phone),
plus a per-link rate limit and file-type and size checks. No extra step for him.

## 6. Acceptance tests (brief section 5)

1. Wall photo DSC04287 (owner-held test photo): found, cropped, straightened, decision + reason.
2. Table photo DSC04235 (owner-held test photo): same despite the table.
3. Deliberately bad photo: dark, blurred and glare variants made in code from a test photo;
   each rejected with the matching single sentence.
4. Good straight-on photo: the 16 approved paintings as uploads; accepted, changes ≤ 10%, colours
   match (mean colour difference ΔE00 reported per painting).
Output: an HTML report with before/after pairs and the measurement table for each.
Images stay out of the repo: tests read photos from a local folder named by an environment
variable and skip when it is unset; the report is shared with the owner, not committed.

## 7. Open picks for the owner

A. Approve the stack and dependency list in section 1 (updated for Shopify).
B. Decided 2026-12-18: measure photo faults (section 3).
C. Hetzner server: domain/subdomain for the backend, and whether Docker is already installed.
D. Shopify: decided 2026-12-18: build in a free development store (owner's Shopify Partner account);
   move to a paid plan only at launch (Basic was $49 CAD/mo + tax on 2026-12-18). Before the theme work, a test:
   upload one painting to Shopify and check the served image keeps its colours and sRGB profile.
