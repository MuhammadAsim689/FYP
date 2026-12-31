// `npm run dev`: starts the FastAPI backend (port 5000) and the Vite front end (port 5173) together.
// Extra arguments go to Vite, e.g. `npm run dev -- --port 5199`. `npm run dev:web` starts only the front end.

import { spawn, spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import net from "node:net";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const backend = path.join(root, "backend");
const isWindows = process.platform === "win32";
const python = isWindows
    ? path.join(backend, ".venv", "Scripts", "python.exe")
    : path.join(backend, ".venv", "bin", "python");
const vite = path.join(root, "node_modules", "vite", "bin", "vite.js");
const BACKEND_PORT = 5000;

const children = [];
let stopping = false;

const portInUse = (port) =>
    new Promise((resolve) => {
        const socket = net.connect({ port, host: "127.0.0.1" });
        socket.setTimeout(1500);
        socket.once("connect", () => { socket.destroy(); resolve(true); });
        socket.once("timeout", () => { socket.destroy(); resolve(false); });
        socket.once("error", () => resolve(false));
    });

function stopAll(code = 0) {
    if (stopping) return;
    stopping = true;
    for (const child of children) {
        if (child.exitCode !== null) continue;
        if (isWindows) spawnSync("taskkill", ["/pid", String(child.pid), "/T", "/F"], { stdio: "ignore" });
        else child.kill("SIGTERM");
    }
    process.exit(code);
}

function start(label, command, args, cwd) {
    const child = spawn(command, args, { cwd, stdio: ["ignore", "pipe", "pipe"] });
    children.push(child);
    const forward = (stream, target) => {
        let pending = "";
        stream.on("data", (chunk) => {
            const lines = (pending + chunk.toString()).split(/\r?\n/);
            pending = lines.pop();
            for (const line of lines) if (line.trim()) target.write(`[${label}] ${line}\n`);
        });
    };
    forward(child.stdout, process.stdout);
    forward(child.stderr, process.stderr);
    child.on("exit", (code) => {
        if (!stopping) {
            console.log(`[${label}] stopped (exit code ${code}). Stopping everything.`);
            stopAll(code ?? 1);
        }
    });
    return child;
}

process.on("SIGINT", () => stopAll(0));
process.on("SIGTERM", () => stopAll(0));

if (await portInUse(BACKEND_PORT)) {
    console.log(`[backend] Something is already running on port ${BACKEND_PORT}; using it. If the app misbehaves, close that window and run this again.`);
} else if (!existsSync(python)) {
    console.log("[backend] The backend environment is missing, so only the front end will start. Set it up once:");
    console.log("          cd backend && python -m venv .venv && .venv\\Scripts\\python -m pip install -r requirements.txt");
    console.log("          .venv\\Scripts\\python -m alembic upgrade head && .venv\\Scripts\\python seed.py");
} else {
    console.log(`[backend] Starting on http://localhost:${BACKEND_PORT} (restarts by itself when backend code changes).`);
    start("backend", python, ["-m", "uvicorn", "app.main:app", "--port", String(BACKEND_PORT), "--reload", "--reload-dir", "app"], backend);
}

start("frontend", process.execPath, [vite, ...process.argv.slice(2)], root);
