# Survival LLM (Brandon Faloona's fork)

This is a fork of [anonnerdfrenzy/survival-llm](https://github.com/anonnerdfrenzy/survival-llm). The project, its releases and its web page belong to the original. To get the app, go there.

The fork holds pull requests in progress for the original project.

| Branch | What it is |
|---|---|
| `main` | A copy of the original's main branch |
| `fork-main` | The same, plus a tests workflow and the tools that keep this fork |
| `fork-integration` | The open pull requests below, merged together to try them as one app. It is rebuilt and force-pushed. Run it from source; it has no installer and does not update itself |

## In `fork-integration`

Each upstream PR below is open in the [original's pull request list](https://github.com/anonnerdfrenzy/survival-llm/pulls).

<!-- fork-integration-list:start -->

| Change | What it does |
|---|---|
| upstream PR 33 | fix: a search with a topic no longer comes back empty |
| upstream PR 35 | Keep multiplication signs that the page's Markdown renderer read as italics |
| upstream PR 38 | Accessibility: a spec, and fixes for the Level A failures |
| upstream PR 39 | Reader: Back to results, and keep the person's search when an answer arrives |
| upstream PR 40 | Reader: Save and Copy buttons, to keep an article as a text file |
| fork patch `back-hides-save.patch` | Hides the Save buttons when Back returns to the results. Needs upstream PR 39 and PR 40 together; drop it when the second of them carries the fix |

<!-- fork-integration-list:end -->

The original's maintainer decides what goes into the app. The fork patch only makes two of the pull requests work together. Please report problems with the app on the original project.

The app's own README: [README.md](../README.md). How this fork is kept: [fork/README.md](../fork/README.md).
