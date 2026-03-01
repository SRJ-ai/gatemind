// Node.js launcher for GATEMind FastAPI backend
// Used by .claude/launch.json — spawns uvicorn via the Windows Python launcher
const { spawn } = require('child_process');
const path = require('path');

const proc = spawn('C:\\Windows\\py.exe', [
  '-m', 'uvicorn', 'main:app',
  '--reload',
  '--host', '0.0.0.0',
  '--port', '8000'
], {
  cwd: path.join(__dirname),
  stdio: 'inherit',
  shell: false
});

proc.on('error', (err) => { console.error('Failed to start uvicorn:', err.message); });
proc.on('exit', (code) => { process.exit(code ?? 0); });
