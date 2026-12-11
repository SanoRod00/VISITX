import Database from "better-sqlite3";
import { readFileSync } from "node:fs";
import path from "node:path";

const databasePath = path.resolve(process.cwd(), "visitx.db");
const schemaPath = path.resolve(process.cwd(), "src", "db", "schema.sql");
const database = new Database(databasePath);

database.exec(readFileSync(schemaPath, "utf8"));

const seed = database.transaction(() => {
  database
    .prepare("INSERT OR REPLACE INTO venues (id, name) VALUES (?, ?)")
    .run("venue-kigali-heritage-museum", "Kigali Heritage Museum");

  database
    .prepare(
      "INSERT OR REPLACE INTO tours (id, venue_id, title, join_code, sign_language) VALUES (?, ?, ?, ?, ?)",
    )
    .run("tour-museum-highlights", "venue-kigali-heritage-museum", "Museum highlights", "DEMO1", "asl");

  const insertStop = database.prepare(
    "INSERT OR REPLACE INTO stops (id, tour_id, position, title, text, simple_text, marker_id, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
  );

  [
    [1, "Welcome to the museum", "Discover the stories preserved in Kigali Heritage Museum."],
    [2, "The royal drum", "Learn how royal drums announced important events."],
    [3, "Community traditions", "Explore traditions shared across generations."],
    [4, "Looking forward", "See how heritage continues to inspire Kigali today."],
  ].forEach(([position, title, text]) => {
    insertStop.run(
      `stop-${position}`,
      "tour-museum-highlights",
      position,
      title,
      text,
      text,
      position,
      "draft",
    );
  });
});

seed();
database.close();
console.log("Seeded Kigali Heritage Museum / Museum highlights (DEMO1) with 4 draft stops.");
