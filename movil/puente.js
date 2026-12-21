(() => {
  const callbacks = new Map();
  const app = !!window.Nucleo;
  async function send(body) {
    if (!app) {
      const reply = await fetch("/movil/api", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Mesa": "1" },
        body: JSON.stringify(body),
      });
      const data = await reply.json().catch(() => ({}));
      if (!reply.ok) throw Error(data.error || "El servicio no respondió.");
      if (data.error) throw Error(data.error);
      return data;
    }
    return new Promise((resolve, reject) => {
      const id = crypto.randomUUID();
      callbacks.set(id, { resolve, reject });
      try {
        window.Nucleo.postMessage(JSON.stringify({ id, body }));
      } catch (e) {
        callbacks.delete(id);
        reject(Error("Mensaje no disponible."));
      }
    });
  }
  if (app)
    window.Nucleo.onmessage = (e) => {
      const { id, value, error } = JSON.parse(e.data),
        entry = callbacks.get(id);
      if (!entry) return;
      callbacks.delete(id);
      if (error) entry.reject(Error(error));
      else entry.resolve(value);
    };
  window.mesaSend = send;
  if (app && location.pathname === "/index.html") {
    const request = window.fetch;
    window.fetch = async (path, opts = {}) => {
      if (!path.startsWith("/api/")) return request(path, opts);
      try {
        const d = await send({
          op: "lab",
          path: path.slice(5),
          data: opts.body ? JSON.parse(opts.body) : null,
        });
        return new Response(d.text ?? JSON.stringify(d), { status: 200 });
      } catch (e) {
        return new Response(JSON.stringify({ error: e.message }), {
          status: 400,
        });
      }
    };
    window.atrasNucleo = () => {
      if (document.querySelector("dialog[open]")) {
        document.querySelector("dialog[open]").close();
        return true;
      }
      if (location.hash && location.hash !== "#inicio") {
        location.hash = "inicio";
        return true;
      }
      return false;
    };
  }
})();
