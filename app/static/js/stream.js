export async function readEvents(response, onEvent) {
  if (!response.body) throw new Error("The browser could not open the response stream.");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let completed = false;
  try {
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      let boundary;
      while ((boundary = /\r?\n\r?\n/.exec(buffer))) {
        const block = buffer.slice(0, boundary.index);
        buffer = buffer.slice(boundary.index + boundary[0].length);
        const data = block.split(/\r?\n/).filter(line => line.startsWith("data:"))
          .map(line => line.slice(5).replace(/^ /, "")).join("\n");
        if (!data) continue;
        const event = JSON.parse(data);
        onEvent(event);
        completed ||= event.event_type === "run_completed";
      }
      if (done) break;
    }
    if (!completed) throw new Error("The response stream ended early. Open the conversation to check saved messages.");
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}
