# DocuScan — Scan & Convert

A mobile-friendly web app (CamScanner-style) that:
- Scans documents from a photo: auto-detects edges, straightens, crops, and cleans up (Color / Grayscale / B&W modes)
- Converts files both ways between **Image, Word, Excel, and PDF**:
  - Image → PDF, Word, Excel
  - Word → PDF, Excel
  - Excel → Word, PDF
  - PDF → Word, Excel

## Stack used (and why)

- **Backend: Python + Flask.** Python has the strongest libraries for this exact job:
  `opencv-python` (edge detection / perspective correction for the scanner),
  `pytesseract` (OCR for image→Word/Excel), `python-docx` / `openpyxl` (Word/Excel
  read+write), `pdf2docx` / `pdfplumber` (PDF↔Word/Excel), and **LibreOffice headless**
  (`soffice --headless`) for high-fidelity Word↔PDF and Excel↔PDF conversion.
  PHP doesn't have equivalents for most of these, so Python is the right call here
  even though your other projects (PHDCI-IMS, JHA Medical Center) are PHP/Laravel.
- **Frontend: plain HTML/CSS/JS** (no framework needed) — fully responsive, works as
  the camera input on mobile via `capture="environment"`.
- **Deployment: Docker → Railway.** The Dockerfile installs Tesseract OCR and
  LibreOffice (writer + calc only, to keep the image smaller) on top of Python.

## Run it locally first

```bash
cd docuscan
pip install -r requirements.txt --break-system-packages   # omit the flag on Windows
python app.py
```
Open `http://localhost:5000` in your browser (or your phone, if it's on the same WiFi —
use your PC's local IP instead of localhost).

> Note: image scanning needs OpenCV, and Word/Excel↔PDF needs LibreOffice installed
> on your machine (`soffice` command). OCR needs Tesseract installed. Locally on
> Windows this means installing the Tesseract-OCR installer and LibreOffice separately.
> **This is exactly why Docker is worth it** — the Dockerfile installs all of this for
> you automatically, so you don't need to set any of it up by hand on Railway.

## Deploy to Railway

1. Push this folder to a **GitHub repo** (Railway deploys from GitHub).
2. Go to [railway.app](https://railway.app) → **New Project** → **Deploy from GitHub repo**
   → pick your repo.
3. Railway will detect the `Dockerfile` automatically and build from it — no extra config needed.
4. Once it deploys, go to the service → **Settings → Networking → Generate Domain**
   to get your public URL.
5. That's it — open the URL on your phone, it's the same site.

### About Railway's free tier (as of 2026)

Railway no longer has a permanent unlimited free tier. New accounts get a **30-day,
$5 one-time trial credit** (no card required to start). After that it drops to a
**$1/month Free plan** with reduced limits (0.5 GB RAM, 1 vCPU), or you can move to the
**Hobby plan ($5/month minimum, usage-based)**.

This app installs LibreOffice + Tesseract in the Docker image, so the build is a bit
heavier (~1–1.5 GB image) and Word/Excel↔PDF conversions briefly spike memory while
LibreOffice runs. It will run fine on the trial credit and Hobby plan; the $1/month
Free plan's 0.5 GB RAM may be tight if you convert large files. If that becomes an
issue, the conversion endpoints are exactly where to look first (they're isolated in
`utils/converters.py`).

## Project structure

```
docuscan/
├── app.py                  # Flask routes (/, /api/scan, /api/convert)
├── requirements.txt
├── Dockerfile               # installs Tesseract + LibreOffice + Python deps
├── utils/
│   ├── scanner.py           # auto-crop, perspective fix, color/gray/B&W enhance
│   └── converters.py        # all 9 conversions + format detection
├── templates/
│   └── index.html
└── static/
    ├── css/style.css        # mobile-first responsive styling
    └── js/script.js
```

## Honest limitations (so there are no surprises)

- **Image → Excel** and **PDF → Excel** (when there are no visible table gridlines)
  rebuild rows/columns by guessing from text position. It works well for clean,
  evenly-spaced text, but it's an approximation, not a perfect table reader.
- **OCR accuracy** (image → Word/Excel) depends a lot on photo quality — good lighting,
  flat document, in-focus text gives much better results than a blurry photo.
- **Word ↔ PDF** and **Excel ↔ PDF** use LibreOffice, so formatting fidelity is high
  (this is the same engine LibreOffice itself uses).
- **Word → Excel** and **Excel → Word** aren't standard conversions anywhere (these
  formats aren't really "the same content"), so this app moves the *text and tables*
  across — paragraphs become rows in Excel, sheet rows become a Word table.
