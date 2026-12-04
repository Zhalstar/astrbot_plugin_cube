export function showComparison(dialog, results, localize) {
  const rows = dialog.querySelector("tbody");
  rows.replaceChildren();
  const timeFormat = new Intl.NumberFormat(document.documentElement.lang, { maximumFractionDigits: 2 });
  for (const result of results) {
    const row = rows.insertRow();
    const label = document.createElement("th");
    label.scope = "row";
    label.textContent = localize("algorithms." + result.algorithm);
    row.append(label);
    const turns = row.insertCell();
    turns.textContent = result.turns ?? localize(result.timed_out ? "searchTimedOut" : "noSolution");
    row.insertCell().textContent = result.elapsed_ms === null ? "–" : timeFormat.format(result.elapsed_ms);
    if (result.notation === null) continue;
    const notationRow = rows.insertRow();
    notationRow.className = "comparison-notation";
    const notationCell = notationRow.insertCell();
    notationCell.colSpan = 3;
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = localize(result.optimal ? "optimalSolution" : "solution");
    const notation = document.createElement("code");
    notation.textContent = result.notation;
    details.append(summary, notation);
    notationCell.append(details);
  }
  dialog.showModal();
}
