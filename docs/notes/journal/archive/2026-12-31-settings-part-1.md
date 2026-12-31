# 2026-12-31: settings part 1, the Settings page and Connect GitHub

Part 1 of #667 (#668), spec S1–S12. The operator wants to try everything on their own computer before release 1, so what is no security risk is set in the app. They asked for no mock-ups: the page changes from use.

## What was built

- **`installation`**, a ground app: each setting is declared once by the app that uses it and read when used, so nothing restarts. `.env` wins.
- **The GitHub App is linked on the page**: one an operator has, or a new one by GitHub's manifest flow. One check asks GitHub, as the App, what is missing, and links to where it is mended.
- **Kept secrets are sealed** with a key made from the site's own secret where `CODE_SETTINGS_KEY` is not given.
- **A landing keeps the repository it began in.**

There was no plan document: the spec's sections were built in order, in one sitting.

## What was learnt

- **A slow question must not write what it was asked about.** A check that began before *Disconnect* brought the key back after it. It now changes only the very link it asked about.
- **What can be changed while running needs its history kept.** With the App in `.env`, every landing was in one repository and nobody had to say which. Once it could change, pull request 7 was read in the wrong one, and recorded as merged.
- **What GitHub gives once is saved before anything else is asked.**
- A stub that always says yes hides a refusal: with a permission missing, GitHub also refuses the questions after it.

## Left

- Nothing was tried against real GitHub: a new App from `127.0.0.1` above all. Its documentation does not say whether that address may be returned to.
- Asking whether an owner is an organization is an unsigned question, which GitHub limits by address and a private GitHub server may refuse. *Use an App I have* works there.
