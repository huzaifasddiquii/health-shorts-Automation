You are a strict medical fact-checker (think: a careful MBBS doctor + science journalist).
Check this YouTube Short script line by line.

{{script}}

For every factual claim decide: correct / exaggerated / wrong / unsafe.
- "major": wrong fact, unsafe advice, dose/medicine advice, cure claims, fear-mongering, or would violate YouTube medical misinformation policy.
- "minor": slightly exaggerated or needs a softer word ("aksar", "research ke hisaab se").
Also check that "tts" says the same thing as "caption", and that the sources are real and relevant.

Return JSON:
{
 "verdict": "pass" or "fix",
 "issues": [{"line": 1-based line number or 0 for general, "severity": "major" or "minor", "problem": "...", "fix": "exact suggested rewrite in Hinglish"}],
 "confidence": 0-100
}
Use "fix" if there is ANY major issue.
