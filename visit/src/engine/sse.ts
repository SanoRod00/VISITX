// A small Server-Sent Events parser. fetch() is used instead of EventSource
// so the engine sees ": ping" comments (the liveness signal) and can abort.

export type SseMessage = { event: string; id: string | null; data: string };

export class SseParser {
  private buffer = "";
  private event = "";
  private id: string | null = null;
  private data: string[] = [];

  /** Feed decoded text; returns the messages it completed. Comments are
   *  returned as event ":" so the caller knows the stream is alive. */
  push(text: string): SseMessage[] {
    this.buffer += text;
    const out: SseMessage[] = [];
    let end: number;
    while ((end = this.buffer.search(/\r\n|\r|\n/)) >= 0) {
      const line = this.buffer.slice(0, end);
      const width = this.buffer.startsWith("\r\n", end) ? 2 : 1;
      this.buffer = this.buffer.slice(end + width);
      this.line(line, out);
    }
    return out;
  }

  private line(line: string, out: SseMessage[]): void {
    if (line === "") {
      if (this.data.length > 0) {
        out.push({ event: this.event || "message", id: this.id, data: this.data.join("\n") });
      }
      this.event = "";
      this.id = null;
      this.data = [];
      return;
    }
    if (line.startsWith(":")) {
      out.push({ event: ":", id: null, data: line.slice(1).trim() });
      return;
    }
    const colon = line.indexOf(":");
    const field = colon < 0 ? line : line.slice(0, colon);
    let value = colon < 0 ? "" : line.slice(colon + 1);
    if (value.startsWith(" ")) value = value.slice(1);
    if (field === "event") this.event = value;
    else if (field === "data") this.data.push(value);
    else if (field === "id") this.id = value;
    // "retry" and unknown fields: the engine keeps its own timings.
  }
}
