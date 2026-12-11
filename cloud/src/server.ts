import express from "express";
import path from "node:path";

const app = express();
const port = Number(process.env.PORT ?? 4000);

app.use((_request, response, next) => {
  response.setHeader("Access-Control-Allow-Origin", "http://localhost:5173");
  next();
});

app.get("/api/health", (_request, response) => {
  response.json({ ok: true });
});

app.use("/media", express.static(path.resolve(process.cwd(), "media")));

app.listen(port, () => {
  console.log(`VisitX cloud listening on http://localhost:${port}`);
});
