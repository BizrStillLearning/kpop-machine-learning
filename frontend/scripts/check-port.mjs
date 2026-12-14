// Fails `npm run dev` early when another program already answers on the dev port.
// Windows lets a second process bind the same port on another address (e.g. 127.0.0.1 vs ::),
// so `localhost:3000` could silently reach the other program instead of this app.
import net from "node:net";

const port = Number(process.argv[2] ?? 3000);

function probe(host) {
  return new Promise((resolve) => {
    const socket = net.connect({ host, port });
    socket.setTimeout(1000);
    socket.once("connect", () => (socket.destroy(), resolve(true)));
    socket.once("timeout", () => (socket.destroy(), resolve(false)));
    socket.once("error", () => resolve(false));
  });
}

const busy = (await Promise.all(["127.0.0.1", "::1"].map(probe))).some(Boolean);
if (busy) {
  console.error(
    `Port ${port} is already in use by another program. Free it first (see README, ` +
      `"Port 3000 sudah digunakan"): netstat -ano | findstr :${port}`,
  );
  process.exit(1);
}
