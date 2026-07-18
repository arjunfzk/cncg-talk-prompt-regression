"""A deterministic stand-in for a real LLM.

Why mock? A conference demo must be reproducible, offline, free, and fast.
This function is the ONLY place that fakes anything. To use a real model,
replace `generate()` with a call to your provider (Anthropic / OpenAI) at
temperature 0 and delete the logic below -- everything else in the pipeline
(dataset, scoring, container, Argo Workflow) stays exactly the same.
"""

# The model's latent "capability": guess a category from keywords in the message.
_KEYWORDS = {
    "billing": ["charged", "invoice", "subscription", "refund", "payment", "amount", "billed"],
    "bug":     ["crash", "error", "empty file", "broken", "doesn't work", "bug", "fails"],
    "feature": ["add ", "dark mode", "feature", "single sign-on", "sso", "support "],
    "account": ["password", "log in", "login", "email address", "account", "sign in"],
}


def _latent_category(text):
    t = text.lower()
    for category, keywords in _KEYWORDS.items():
        if any(k in t for k in keywords):
            return category
    return "other"


def _allowed_categories(prompt):
    """The prompt defines the taxonomy on a line like 'Categories: a, b, c'."""
    for line in prompt.splitlines():
        if line.lower().startswith("categories:"):
            return [c.strip() for c in line.split(":", 1)[1].split(",")]
    return ["other"]


def generate(prompt, user_input):
    """Return the model's answer for one input, under the given prompt."""
    category = _latent_category(user_input)
    allowed = _allowed_categories(prompt)
    # If the prompt's taxonomy no longer lists this category, the model falls
    # back to "other". That is exactly the silent regression prompt v2 causes:
    # someone "simplified" the category list and quietly broke feature routing.
    if category not in allowed:
        category = "other"
    return category
