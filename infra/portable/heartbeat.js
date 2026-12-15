// The service sees a disconnect even when the browser cannot send a last request.
(() => {
  let connection;
  addEventListener("pageshow", () => {
    connection = new EventSource("/heartbeat");
  });
  addEventListener("pagehide", () => connection?.close());
})();
