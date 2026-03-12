from flask import Flask, request, jsonify, send_file, Response
import os, json, csv, threading, sys, subprocess

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'
os.makedirs('uploads', exist_ok=True)

progress = {'phase': 0, 'message': 'Waiting...', 'risk': None, 'completed': False, 'error': None}

def run_optimizer(csv_path, json_path):
    global progress
    try:
        progress['phase'] = 1
        progress['message'] = 'Starting optimization...'
        result = subprocess.run(
            [sys.executable, 'scheduler.py', csv_path, json_path],
            capture_output=True, text=True, timeout=300
        )
        if result.returncode == 0:
            with open(json_path, 'r') as f:
                data = json.load(f)
            progress['risk'] = data.get('estimated_total_risk', 'N/A')
            progress['completed'] = True
            progress['message'] = 'Optimization complete!'
        else:
            progress['error'] = result.stderr
            progress['message'] = 'Error occurred'
    except Exception as e:
        progress['error'] = str(e)
        progress['message'] = 'Error occurred'

@app.route('/')
def index():
    with open(os.path.join(os.path.dirname(__file__), 'index.html'), 'r', encoding='utf-8') as f:
        return Response(f.read(), mimetype='text/html')

@app.route('/upload', methods=['POST'])
def upload():
    global progress
    progress = {'phase': 0, 'message': 'Processing...', 'risk': None, 'completed': False, 'error': None}
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    if file and file.filename.endswith('.csv'):
        csv_path = os.path.join(app.config['UPLOAD_FOLDER'], 'input.csv')
        json_path = os.path.join(app.config['UPLOAD_FOLDER'], 'result.json')
        file.save(csv_path)
        patients = []
        with open(csv_path, 'r', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                patients.append(row)
        thread = threading.Thread(target=run_optimizer, args=(csv_path, json_path))
        thread.start()
        return jsonify({'success': True, 'patients': patients, 'count': len(patients)})
    return jsonify({'error': 'Invalid file type'}), 400

@app.route('/progress')
def get_progress():
    return jsonify(progress)

@app.route('/result')
def get_result():
    json_path = os.path.join(app.config['UPLOAD_FOLDER'], 'result.json')
    if os.path.exists(json_path):
        with open(json_path, 'r') as f:
            return jsonify(json.load(f))
    return jsonify({'error': 'No results yet'}), 404

@app.route('/download')
def download():
    json_path = os.path.join(app.config['UPLOAD_FOLDER'], 'result.json')
    if os.path.exists(json_path):
        return send_file(json_path, as_attachment=True, download_name='submission.json')
    return jsonify({'error': 'No file to download'}), 404

if __name__ == '__main__':
    app.run(debug=True, port=5000)
