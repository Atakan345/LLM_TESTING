import rawDataset from "../../../Datasets/summ_eval_100.json?raw"

function normalizeEntry(entry) {
  if (!entry || typeof entry !== "object") {
    return null
  }
  const context = typeof entry.context === "string" ? entry.context.trim() : ""
  if (!context) {
    return null
  }
  const idRaw = entry.id
  const id = typeof idRaw === "string" ? idRaw : (idRaw != null ? String(idRaw) : "")
  const goldSummary =
    typeof entry.gold_summary === "string" && entry.gold_summary.trim()
      ? entry.gold_summary.trim()
      : null
  const preview =
    context.length > 220 ? `${context.slice(0, 220)}…` : context

  return {
    id,
    context,
    preview,
    gold_summary: goldSummary,
  }
}

function parseDataset(rawJson) {
  try {
    const parsed = JSON.parse(rawJson)
    if (!Array.isArray(parsed)) {
      return []
    }
    return parsed
      .map(normalizeEntry)
      .filter((item) => item !== null)
  } catch (err) {
    console.error("Failed to parse summ_eval_100.json", err)
    return []
  }
}

export const EDGE_CASE_PROMPTS = parseDataset(rawDataset)

export function buildEdgeCaseConfig(entry) {
  if (!entry) {
    return ""
  }

  const payload = {
    contexts: [
      {
        id: entry.id || undefined,
        context: entry.context,
      },
    ],
  }

  if (entry.gold_summary) {
    payload.contexts[0].gold_summary = entry.gold_summary
  }

  return JSON.stringify(payload, null, 2)
}

