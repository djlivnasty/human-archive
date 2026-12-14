export type Message = {
  role: "system" | "user" | "assistant";
  content: string;
};

export const SYSTEM_PROMPT =
  "You are an archive analyst working on fragmentary texts from Mediterranean " +
  "and Near Eastern antiquity. Answer only from the <archive>. Cite every " +
  "factual claim with the exact tag of the passage you used, in the form " +
  "[DOC_ID:SECTION]. If the archive does not support an answer, say so " +
  "explicitly instead of guessing.";

// Byte-stable prefix: system prompt + serialized archive, query last.
// Nothing dynamic may enter the prefix or the provider's prompt cache misses.
export function buildMessages(archive: string, query: string): Message[] {
  return [
    {
      role: "system",
      content: `${SYSTEM_PROMPT}\n\n<archive>\n${archive}\n</archive>`,
    },
    { role: "user", content: query },
  ];
}
