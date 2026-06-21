import os
import uuid
import shutil
import tempfile

from flask import Flask, request, render_template, send_file, jsonify, after_this_request

from utils.scanner import enhance_document
from utils.converters import convert_file, EXT_TO_KIND

app = Flask(__name__, template_folder="frontend")
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # 25 MB upload limit

UPLOAD_DIR = os.path.join(tempfile.gettempdir(), "docuscan_uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/scan", methods=["POST"])
def api_scan():
    """Receive a raw photo, return an enhanced 'scanned' version."""
    if "image" not in request.files:
        return jsonify({"error": "No image uploaded"}), 400

    file = request.files["image"]
    mode = request.form.get("mode", "color")        # color | gray | bw
    auto_crop = request.form.get("auto_crop", "true") == "true"

    try:
        image_bytes = file.read()
        result_bytes = enhance_document(image_bytes, mode=mode, auto_crop=auto_crop)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    out_path = os.path.join(UPLOAD_DIR, f"scan_{uuid.uuid4().hex}.jpg")
    with open(out_path, "wb") as f:
        f.write(result_bytes)

    @after_this_request
    def cleanup(response):
        try:
            os.remove(out_path)
        except OSError:
            pass
        return response

    return send_file(out_path, mimetype="image/jpeg")


@app.route("/api/convert", methods=["POST"])
def api_convert():
    """Receive a file + target format, return the converted file."""
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    target = request.form.get("target")  # image | word | excel | pdf
    if target not in ("image", "word", "excel", "pdf"):
        return jsonify({"error": "Invalid target format"}), 400

    file = request.files["file"]
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in EXT_TO_KIND:
        return jsonify({"error": f"Unsupported file type: {ext}"}), 400

    work_dir = tempfile.mkdtemp(dir=UPLOAD_DIR)
    input_path = os.path.join(work_dir, file.filename)
    file.save(input_path)

    try:
        output_path = convert_file(input_path, target)
    except Exception as e:
        shutil.rmtree(work_dir, ignore_errors=True)
        return jsonify({"error": str(e)}), 500

    download_name = os.path.basename(output_path)

    @after_this_request
    def cleanup(response):
        shutil.rmtree(work_dir, ignore_errors=True)
        try:
            shutil.rmtree(os.path.dirname(output_path), ignore_errors=True)
        except OSError:
            pass
        return response

    return send_file(output_path, as_attachment=True, download_name=download_name)


@app.route("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
