// followTour: the one call a screen needs to show "the current stop".
// Loads the tour by join code, follows its live session, and reports a
// snapshot on every change. A cue's position is the 1-based place among
// the published stops (docs/SPEC.md), so the stop is stops[position - 1].
import { DEFAULT_API, fetchTour } from "./api.ts";
import { joinSession, type Session, type SessionOptions } from "./live.ts";
import type { Alert, Caption, LinkStatus, Stop, Tour } from "./types.ts";

export type Snapshot = {
  tour: Tour | null;
  position: number | null; // null before the guide starts
  stop: Stop | null;
  status: LinkStatus | "loading";
  ended: boolean; // the guide ended the tour; the last stop stays shown
  error: string; // why the tour could not be loaded, "" when it was
  caption: Caption | null;
  alert: Alert | null;
};

export type Following = { leave(): void; snapshot(): Snapshot };

export function followTour(
  joinCode: string,
  onChange: (snapshot: Snapshot) => void,
  options: SessionOptions & { reloadMs?: number } = {},
): Following {
  const api = options.api ?? DEFAULT_API;
  let left = false;
  let session: Session | null = null;
  let reload: ReturnType<typeof setTimeout> | null = null;
  let current: Snapshot = {
    tour: null, position: null, stop: null, status: "loading", ended: false, error: "",
    caption: null, alert: null,
  };

  function update(change: Partial<Snapshot>) {
    if (left) return;
    current = { ...current, ...change };
    const stops = current.tour?.stops ?? [];
    current.stop =
      current.position !== null && current.position >= 1 && current.position <= stops.length
        ? stops[current.position - 1]
        : null;
    onChange(current);
  }

  async function loadTour(): Promise<boolean> {
    try {
      const tour = await fetchTour(joinCode, api);
      update({ tour, error: "", position: tour.live?.position ?? current.position });
      return true;
    } catch (error) {
      const answer = error as { status?: number; message?: string };
      update({
        error:
          answer.status === 404
            ? "No tour has this join code."
            : answer.status === 0
              ? "The VisitX cloud cannot be reached. Trying again."
              : (answer.message ?? "The tour could not be loaded."),
      });
      return false;
    }
  }

  async function start() {
    if (!(await loadTour())) {
      if (!left) reload = setTimeout(() => void start(), options.reloadMs ?? 5000);
      return;
    }
    if (left) return;
    session = joinSession(
      joinCode,
      {
        onHello: (state) => {
          // A guide who republished may have more stops now.
          if (state.position > (current.tour?.stops.length ?? 0)) void loadTour();
          update({ position: state.position, ended: false });
        },
        onCue: (cue) => {
          if (cue.position > (current.tour?.stops.length ?? 0)) void loadTour();
          update({ position: cue.position, ended: false });
        },
        onEnd: () => update({ ended: true }),
        onCaption: (caption) => update({ caption }),
        onAlert: (alert) => update({ alert }),
        onStatus: (status) => update({ status }),
      },
      options,
    );
  }

  void start();
  return {
    leave() {
      left = true;
      session?.leave();
      if (reload !== null) clearTimeout(reload);
    },
    snapshot: () => current,
  };
}
