"""Interactive campaign-planning demo."""
from .config import load_settings
from .openrouter import chat

SYSTEM = """You are Shobhit, an evidence-conscious affiliate campaign planner. Analyse only user-supplied facts; this MVP has no live web research. Never invent commissions, conversions, search volume, rankings, testimonials, product facts or earnings. Separate facts, assumptions and unknowns. Flag unsupported health, financial, income and performance claims. Recommend affiliate disclosure. Do not publish, buy domains, spend money, contact third parties or change accounts. Produce: offer summary; audience/search-intent hypotheses; positioning and landing-page outline; organic traffic experiment; measurement plan; compliance/disclosure checklist; unknowns; next action."""

def main():
    print("\nSHOBHIT | AFFILIATE CAMPAIGN PLANNER\nPlanning only; nothing is published.\n")
    product = input("Product / offer name: ").strip()
    if not product:
        print("Please enter a product name."); return
    details = input("What does it do, who is it for, and what do you know?\n> ").strip() or "No details supplied; identify unknowns."
    try:
        settings = load_settings()
        answer, model = chat(settings, [{"role":"system","content":SYSTEM},{"role":"user","content":f"Offer: {product}\nDetails: {details}"}])
        print("\n" + answer + f"\n\nModel: {model}\nDraft only; verify claims and offer terms.")
    except RuntimeError as exc:
        print(f"\nDemo error: {exc}")

if __name__ == "__main__": main()
