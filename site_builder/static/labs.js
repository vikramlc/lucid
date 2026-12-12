/* Deterministic educational models. No API calls or published benchmark results. */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.LucidLabs = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";
  const documents = [
    {
      id: "concise",
      title: "A concise explanation",
      text: "Retrieval quality depends on useful evidence.",
    },
    {
      id: "repeated",
      title: "A longer, repetitive passage",
      text: "Retrieval quality retrieval quality is the subject of this broad overview of systems, examples, background, methods, discussions and many additional observations for readers.",
    },
    {
      id: "partial",
      title: "A partial match",
      text: "Good evidence improves answer quality.",
    },
  ];
  const examples = [
    { id: "A", score: 0.92, relevant: true },
    { id: "B", score: 0.83, relevant: true },
    { id: "C", score: 0.76, relevant: false },
    { id: "D", score: 0.68, relevant: true },
    { id: "E", score: 0.58, relevant: false },
    { id: "F", score: 0.49, relevant: true },
    { id: "G", score: 0.36, relevant: false },
    { id: "H", score: 0.12, relevant: false },
  ];
  function unit(value) {
    const n = Number(value);
    return Number.isFinite(n) ? Math.max(0, Math.min(1, n)) : 0;
  }
  function rank(penalty) {
    const alpha = unit(penalty);
    return documents
      .map((d) => {
        const words = d.text.toLowerCase().match(/[a-z]+/g) || [];
        const matches = words.filter(
          (w) => w === "retrieval" || w === "quality",
        ).length;
        return {
          ...d,
          words: words.length,
          matches,
          score: matches / Math.pow(words.length, alpha),
        };
      })
      .sort((a, b) => b.score - a.score || a.id.localeCompare(b.id));
  }
  function classify(threshold) {
    const cutoff = unit(threshold),
      counts = { tp: 0, fp: 0, fn: 0, tn: 0 };
    const rows = examples.map((e) => {
      const accepted = e.score >= cutoff;
      const outcome = accepted
        ? e.relevant
          ? "tp"
          : "fp"
        : e.relevant
          ? "fn"
          : "tn";
      counts[outcome]++;
      return { ...e, accepted, outcome };
    });
    const { tp, fp, fn, tn } = counts;
    return {
      ...counts,
      rows,
      precision: tp + fp ? tp / (tp + fp) : null,
      recall: tp + fn ? tp / (tp + fn) : null,
      accuracy: (tp + tn) / examples.length,
    };
  }
  return { rank, classify };
});
