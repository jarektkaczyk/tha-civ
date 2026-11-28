// Electric cars month by month: the lens "Electric share of new cars" (ev_share_cars) plays on the shared motion
// clock (month axis). Each frame paints every hex with its province's share of battery electric cars among the new
// private cars registered in that month (timelapse.json ev_cars, Department of Land Transport). The legend names the
// frame's own month. The lens is the layer's switch: the layer is on while its lens is shown.
import { esc } from "../../format.js";
import { t, pct, date } from "../../i18n.js";
import { recolour, placeOf } from "../timelapse/legend.js";

const SPEED = 2; // months per second at 1x

export function install(app) {
  const motion = app.motion;
  if (!motion) return;
  const lens = app.lensById.get("ev_share_cars");
  if (!lens) return;
  const size = app.w.grid.size;
  const owner = app.w.raw.owner;
  const own = lens.values;
  const arr = new Array(size).fill(null);
  let doc = null, shown = -1, loading = null, wanted = null, stateOf = null;
  const months = () => doc?.months || ["2026-01", "2026-10"];
  const first = () => motion.month(months()[0]), last = () => motion.month(months()[months().length - 1]);
  const load = () => (loading ??= app.loadData("timelapse").then((d) => {
    const ev = d?.ev_cars;
    if (!ev?.months?.length) return;
    doc = ev;
    // world state index -> column of the file (the same order today; matched by code to be safe)
    const col = new Map(ev.states.map((c, j) => [c, j]));
    stateOf = app.w.raw.states.map((s) => col.get(s.fips) ?? -1);
    // A link that opens on this lens starts the clock before the months are known: rewind to the first month.
    if (app.state.lens === lens) wanted = motion.reducedMotion ? last() : first();
  }));
  const idx = (tt) => (doc ? Math.max(0, Math.min(doc.months.length - 1, Math.floor(tt) - first())) : -1);
  motion.register({
    id: "ev-cars-months",
    name: t("Electric cars by month"),
    data: "timelapse",
    axis: "month",
    get range() { return [first(), last()]; },
    get start() { return motion.reducedMotion ? last() : first(); },
    step: 1,
    speed: SPEED,
    loop: false,
    label: (tt) => date(months()[Math.max(0, Math.min(months().length - 1, Math.floor(tt) - first()))]),
    active: () => app.state.lens === lens,
    load,
    draw(ctx, vp, tt) {
      if (wanted != null && motion.clock.layer === "ev-cars-months") {
        motion.clock.seek(wanted);
        wanted = null;
      }
      const k = idx(tt);
      if (k < 0 || (k === shown && lens.values === arr)) return 0;
      shown = k;
      const row = doc.values[k];
      for (let i = 0; i < size; i++) {
        const o = owner[i];
        const j = o >= 0 ? stateOf[o] : -1;
        arr[i] = j >= 0 ? row[j] : null;
      }
      lens.values = arr;
      recolour(app, lens, t("Battery electric cars as a share of new private cars of up to 7 seats, {month}.", { month: doc.months[k] }), date(doc.months[k]));
      return 0;
    },
    hit(mx, my) {
      if (!doc || shown < 0) return null;
      const cell = app.cellAt(mx, my);
      if (cell < 0 || owner[cell] < 0) return null;
      const v = arr[cell];
      return {
        html: `<b>${esc(placeOf(app, cell, t))}</b><br>${esc(date(doc.months[shown]))}: ${v == null ? esc(t("no data")) : `<b>${esc(pct(v, 1))}</b>`}`,
      };
    },
  });
  app.on("lens", (l) => {
    if (l === lens) wanted = motion.reducedMotion ? last() : first();
    else if (lens.values !== own) { lens.values = own; shown = -1; }
  });
}
