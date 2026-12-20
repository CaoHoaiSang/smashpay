/* SmashPay · Bảng điểm pickleball (đợt 3, mẫu PB3; công tắc multi_sport).
 *
 * Plain functions (test_pickleball_rules.js runs them with node): who serves, from which court,
 * and what the referee calls, under the USA Pickleball rules the app explains in Luật (PB4).
 *   - Side-out scoring (default): only the serving team scores. Doubles: each player of the
 *     serving team serves until they lose a rally, then the partner ("server 2"); after the
 *     second fault the serve goes to the other team ("side out"). The very first service turn
 *     of a game has one server only, so the call starts "0 – 0 – 2".
 *   - Rally scoring (some events): every rally scores, the rally winner serves next.
 *   - The server moves to the other court after each point their team wins; server 2 starts
 *     from the court the partner is not standing in; after a side out the new server starts
 *     from the right (singles and rally scoring: right on an even score, left on an odd one).
 *   - A game ends at the target (11, 15 or 21) with a 2-point lead. No cap.
 * Nothing here talks to the network or stores anything.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.SmashPB = api;
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const other = (side) => (side === "A" ? "B" : "A");
  const swapCourt = (court) => (court === "R" ? "L" : "R");

  /** A new game: `serving` = "A" or "B". */
  function start(serving, opts = {}) {
    const doubles = opts.doubles !== false;
    return { a: 0, b: 0, serving: serving === "B" ? "B" : "A", server: doubles && !opts.rally ? 2 : 1, court: "R" };
  }

  /** One rally won by `winner` ("A"/"B"). Returns the next state and whether a point was scored. */
  function rally(state, winner, opts = {}) {
    const doubles = opts.doubles !== false;
    const s = { ...state };
    const key = winner === "A" ? "a" : "b";
    const byScore = (side) => ((side === "A" ? s.a : s.b) % 2 === 0 ? "R" : "L");
    if (opts.rally) {
      // Rally scoring: the rally winner serves, from the right when their score is even.
      s[key] += 1;
      s.serving = winner;
      s.court = byScore(winner);
      s.server = 1;
      return { state: s, scored: true, sideOut: winner !== state.serving };
    }
    if (winner === s.serving) {
      s[key] += 1;
      s.court = swapCourt(s.court);
      return { state: s, scored: true, sideOut: false };
    }
    if (doubles && s.server === 1) {
      // The partner serves from the court the first server is not standing in.
      s.server = 2;
      s.court = swapCourt(s.court);
      return { state: s, scored: false, sideOut: false };
    }
    s.serving = other(s.serving);
    s.server = 1;
    // Doubles: the first server after a side out starts on the right. Singles: right on an
    // even score, left on an odd one.
    s.court = doubles ? "R" : byScore(s.serving);
    return { state: s, scored: false, sideOut: true };
  }

  /** "4 – 2 – 1": serving team's score, receiving team's score, server number (doubles). */
  function call(state, opts = {}) {
    const doubles = opts.doubles !== false;
    const mine = state.serving === "A" ? state.a : state.b;
    const theirs = state.serving === "A" ? state.b : state.a;
    if (opts.rally || !doubles) return `${mine}-${theirs}`;
    return `${mine}-${theirs}-${state.server}`;
  }

  /** "A" / "B" once the game is over, else "". */
  function gameWinner(a, b, target) {
    const t = Number(target) || 11;
    if (a >= t && a - b >= 2) return "A";
    if (b >= t && b - a >= 2) return "B";
    return "";
  }

  /** The next point would win the game for `side` (for "GAME POINT" banners). */
  function gamePoint(state, side, target, opts = {}) {
    const t = Number(target) || 11;
    const mine = side === "A" ? state.a : state.b;
    const theirs = side === "A" ? state.b : state.a;
    const canScore = opts.rally || state.serving === side;
    return canScore && mine + 1 >= t && mine + 1 - theirs >= 2;
  }

  return { start, rally, call, gameWinner, gamePoint };
});
