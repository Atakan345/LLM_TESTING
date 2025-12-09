import rawDataset from "../../../Datasets/trivia_qa_700.json?raw"

function parseTriviaDataset(rawText) {
  if (typeof rawText !== "string") {
    return []
  }

  let parsed = []
  try {
    parsed = JSON.parse(rawText)
  } catch (err) {
    console.error("Failed to parse trivia dataset:", err)
    return []
  }

  if (!Array.isArray(parsed)) {
    console.warn("Trivia dataset is not an array")
    return []
  }

  return parsed
    .map((entry) => {
      const question = typeof entry?.question === "string" ? entry.question.trim() : ""
      const answer = typeof entry?.answer === "string" ? entry.answer.trim() : ""
      if (!question) {
        return null
      }
      return {
        question,
        fact: answer,
        domain: "",
        type: "",
      }
    })
    .filter((item) => item !== null)
}

export const FACTUALITY_QUESTIONS = parseTriviaDataset(rawDataset)

export function factualityEntryToPrompt(entry) {
  if (!entry || typeof entry !== "object") {
    return ""
  }
  const question = typeof entry.question === "string" ? entry.question.trim() : ""
  const reference = typeof entry.fact === "string" ? entry.fact.trim() : ""
  if (!question) {
    return ""
  }
  return JSON.stringify({
    question,
    reference,
  })
}
