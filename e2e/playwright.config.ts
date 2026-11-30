import path from 'node:path';
import { defineConfig } from '@playwright/test';

const PORT = 5055;
// The project venv (Windows layout, see CLAUDE.md).
const PYTHON = path.resolve(__dirname, '..', 'venv', 'Scripts', 'python.exe');

export default defineConfig({
  testDir: './tests',
  // One shared app and database, so tests run one after another.
  workers: 1,
  fullyParallel: false,
  reporter: [['list']],
  use: {
    baseURL: `http://127.0.0.1:${PORT}`,
    trace: 'retain-on-failure',
  },
  webServer: {
    command: `"${PYTHON}" server.py ${PORT}`,
    url: `http://127.0.0.1:${PORT}/login`,
    reuseExistingServer: false,
    timeout: 30_000,
  },
});
