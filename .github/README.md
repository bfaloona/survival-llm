# Survival LLM (fork)

This is a fork of [anonnerdfrenzy/survival-llm](https://github.com/anonnerdfrenzy/survival-llm). The app, its releases and every decision about it belong to that project, so please get the app there.

The `fork-integration` branch merges the pull requests listed below so I can test them together. It's rebuilt often from the original project's main branch, runs from source only, and may not match what the original project ends up merging.

If something breaks in `fork-integration`, that's on me, not the original project. Please tell me on this fork's open `fork-integration` pull request.

<!-- fork-integration-list:start -->

| Pull request | What it does |
|---|---|
| PR 33 | fix: a search with a topic no longer comes back empty |
| PR 35 | Keep multiplication signs that the page's Markdown renderer read as italics |
| PR 38 | Accessibility: a spec, and fixes for the Level A failures |
| PR 39 | Reader: Back to results, and keep the person's search when an answer arrives |
| PR 40 | Reader: Save and Copy buttons, to keep an article as a text file |
| fork patch `back-hides-save.patch` | Makes PR 39 and PR 40 work together: hides the Save buttons when Back returns to the results |

<!-- fork-integration-list:end -->

How I keep the fork: [fork/README.md](../fork/README.md).
