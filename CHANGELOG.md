# CHANGELOG

<!-- version list -->

## v0.10.1 (2026-12-13)

### Bug Fixes

- Stop new-wiki planning without a folder and report empty new wikis
  ([#24](https://github.com/leonardo-marziali/llm-wiki/pull/24),
  [`321261b`](https://github.com/leonardo-marziali/llm-wiki/commit/321261b4418c5eb6e989f9b2f5c8e68dbac4a357))


## v0.10.0 (2026-12-12)

### Features

- Add the wiki-update and wiki-create session capture skills
  ([#23](https://github.com/leonardo-marziali/llm-wiki/pull/23),
  [`b59ffdc`](https://github.com/leonardo-marziali/llm-wiki/commit/b59ffdcaac9eba08c68396a66930add1ba4f3e05))


## v0.9.1 (2026-12-08)

### Bug Fixes

- Copy files without extended attributes
  ([#22](https://github.com/leonardo-marziali/llm-wiki/pull/22),
  [`13ee50b`](https://github.com/leonardo-marziali/llm-wiki/commit/13ee50bd0ac5ca92d9a20bed9527858b9c3597b1))

### Chores

- Drop the fixed Markdown indent size from EditorConfig
  ([#20](https://github.com/leonardo-marziali/llm-wiki/pull/20),
  [`efd17b2`](https://github.com/leonardo-marziali/llm-wiki/commit/efd17b23c78013e54f76fadf6049b16102d2a71f))

- Let markdownlint own the Markdown line length
  ([#19](https://github.com/leonardo-marziali/llm-wiki/pull/19),
  [`3df066c`](https://github.com/leonardo-marziali/llm-wiki/commit/3df066cf01879365adfa7ab5a6b7a90ba9c896e1))

### Code Style

- Wrap Python lines over Ruff's 88-column limit
  ([#21](https://github.com/leonardo-marziali/llm-wiki/pull/21),
  [`2e6be4b`](https://github.com/leonardo-marziali/llm-wiki/commit/2e6be4b81389726c5260b6d61b08af145cbffe7b))


## v0.9.0 (2026-12-04)

### Features

- Add `wiki status --all --brief` and use it in the wiki-lookup skill
  ([#18](https://github.com/leonardo-marziali/llm-wiki/pull/18),
  [`23593e5`](https://github.com/leonardo-marziali/llm-wiki/commit/23593e54346c01e5c18f6bd377064a2bd8c9d6e5))

- Add wiki status --all --brief and lighten read-command imports
  ([#18](https://github.com/leonardo-marziali/llm-wiki/pull/18),
  [`23593e5`](https://github.com/leonardo-marziali/llm-wiki/commit/23593e54346c01e5c18f6bd377064a2bd8c9d6e5))

### Performance Improvements

- Import PIL, imagehash, openpyxl and rapidfuzz only where used
  ([#18](https://github.com/leonardo-marziali/llm-wiki/pull/18),
  [`23593e5`](https://github.com/leonardo-marziali/llm-wiki/commit/23593e54346c01e5c18f6bd377064a2bd8c9d6e5))


## v0.8.0 (2026-12-04)

### Bug Fixes

- Cite Mermaid sources by node and edge, not counted lines
  ([#16](https://github.com/leonardo-marziali/llm-wiki/pull/16),
  [`f07fe7c`](https://github.com/leonardo-marziali/llm-wiki/commit/f07fe7c29afcdc1fdb5af664b8691da7a82898b6))

- Keep SVG facts low and separate words in SVG labels
  ([#16](https://github.com/leonardo-marziali/llm-wiki/pull/16),
  [`f07fe7c`](https://github.com/leonardo-marziali/llm-wiki/commit/f07fe7c29afcdc1fdb5af664b8691da7a82898b6))

### Chores

- Name the dev container and document the Claude token in .env.example
  ([#15](https://github.com/leonardo-marziali/llm-wiki/pull/15),
  [`a9d7ae3`](https://github.com/leonardo-marziali/llm-wiki/commit/a9d7ae374e2dd13f3021c907c7ea580b5c32c619))

### Continuous Integration

- Run the PR title check on pull_request
  ([#17](https://github.com/leonardo-marziali/llm-wiki/pull/17),
  [`ef5e2c5`](https://github.com/leonardo-marziali/llm-wiki/commit/ef5e2c510b8a5e7746434a9562aa779fd38dcfaf))

### Documentation

- Close milestone 11 with its test count and real run
  ([#16](https://github.com/leonardo-marziali/llm-wiki/pull/16),
  [`f07fe7c`](https://github.com/leonardo-marziali/llm-wiki/commit/f07fe7c29afcdc1fdb5af664b8691da7a82898b6))

- Describe Mermaid and SVG sources, check libcairo
  ([#16](https://github.com/leonardo-marziali/llm-wiki/pull/16),
  [`f07fe7c`](https://github.com/leonardo-marziali/llm-wiki/commit/f07fe7c29afcdc1fdb5af664b8691da7a82898b6))

- Plan Mermaid and SVG source ingest (M11)
  ([#16](https://github.com/leonardo-marziali/llm-wiki/pull/16),
  [`f07fe7c`](https://github.com/leonardo-marziali/llm-wiki/commit/f07fe7c29afcdc1fdb5af664b8691da7a82898b6))

### Features

- Ingest Mermaid and SVG diagram sources
  ([#16](https://github.com/leonardo-marziali/llm-wiki/pull/16),
  [`f07fe7c`](https://github.com/leonardo-marziali/llm-wiki/commit/f07fe7c29afcdc1fdb5af664b8691da7a82898b6))

- Ingest Mermaid diagram files as fenced text
  ([#16](https://github.com/leonardo-marziali/llm-wiki/pull/16),
  [`f07fe7c`](https://github.com/leonardo-marziali/llm-wiki/commit/f07fe7c29afcdc1fdb5af664b8691da7a82898b6))

- Ingest SVG diagrams as images with their text labels
  ([#16](https://github.com/leonardo-marziali/llm-wiki/pull/16),
  [`f07fe7c`](https://github.com/leonardo-marziali/llm-wiki/commit/f07fe7c29afcdc1fdb5af664b8691da7a82898b6))

- Render SVG files to images and list their text labels
  ([#16](https://github.com/leonardo-marziali/llm-wiki/pull/16),
  [`f07fe7c`](https://github.com/leonardo-marziali/llm-wiki/commit/f07fe7c29afcdc1fdb5af664b8691da7a82898b6))

### Testing

- Cover Mermaid, SVG and page-linked SVG ingest end to end
  ([#16](https://github.com/leonardo-marziali/llm-wiki/pull/16),
  [`f07fe7c`](https://github.com/leonardo-marziali/llm-wiki/commit/f07fe7c29afcdc1fdb5af664b8691da7a82898b6))


## v0.7.0 (2026-12-02)

### Bug Fixes

- Keep config lines and code fences whole when splitting
  ([#14](https://github.com/leonardo-marziali/llm-wiki/pull/14),
  [`85a16e3`](https://github.com/leonardo-marziali/llm-wiki/commit/85a16e3b3f133aa2d30dc4192c11f362936b63c3))

### Documentation

- Close milestone 10 with its test count and real run
  ([#14](https://github.com/leonardo-marziali/llm-wiki/pull/14),
  [`85a16e3`](https://github.com/leonardo-marziali/llm-wiki/commit/85a16e3b3f133aa2d30dc4192c11f362936b63c3))

- Describe JSON and YAML sources in prompts and spec
  ([#14](https://github.com/leonardo-marziali/llm-wiki/pull/14),
  [`85a16e3`](https://github.com/leonardo-marziali/llm-wiki/commit/85a16e3b3f133aa2d30dc4192c11f362936b63c3))

### Features

- Convert JSON and YAML text to fenced markdown
  ([#14](https://github.com/leonardo-marziali/llm-wiki/pull/14),
  [`85a16e3`](https://github.com/leonardo-marziali/llm-wiki/commit/85a16e3b3f133aa2d30dc4192c11f362936b63c3))

- Ingest JSON and YAML config and spec files
  ([#14](https://github.com/leonardo-marziali/llm-wiki/pull/14),
  [`85a16e3`](https://github.com/leonardo-marziali/llm-wiki/commit/85a16e3b3f133aa2d30dc4192c11f362936b63c3))


## v0.6.0 (2026-11-27)

### Bug Fixes

- Make wiki rename and describe safe to fail and move keep the registry honest
  ([#13](https://github.com/leonardo-marziali/llm-wiki/pull/13),
  [`4bab06e`](https://github.com/leonardo-marziali/llm-wiki/commit/4bab06e15ad03df4f912cdd96fdb087ce6d909ab))

### Documentation

- Plan wiki move, rename and describe (M9)
  ([#13](https://github.com/leonardo-marziali/llm-wiki/pull/13),
  [`4bab06e`](https://github.com/leonardo-marziali/llm-wiki/commit/4bab06e15ad03df4f912cdd96fdb087ce6d909ab))

- Record the M9 test count after the review fixes
  ([#13](https://github.com/leonardo-marziali/llm-wiki/pull/13),
  [`4bab06e`](https://github.com/leonardo-marziali/llm-wiki/commit/4bab06e15ad03df4f912cdd96fdb087ce6d909ab))

### Features

- Add manage.describe_wiki ([#13](https://github.com/leonardo-marziali/llm-wiki/pull/13),
  [`4bab06e`](https://github.com/leonardo-marziali/llm-wiki/commit/4bab06e15ad03df4f912cdd96fdb087ce6d909ab))

- Add manage.move_wiki ([#13](https://github.com/leonardo-marziali/llm-wiki/pull/13),
  [`4bab06e`](https://github.com/leonardo-marziali/llm-wiki/commit/4bab06e15ad03df4f912cdd96fdb087ce6d909ab))

- Add manage.rename_wiki ([#13](https://github.com/leonardo-marziali/llm-wiki/pull/13),
  [`4bab06e`](https://github.com/leonardo-marziali/llm-wiki/commit/4bab06e15ad03df4f912cdd96fdb087ce6d909ab))

- Add wiki move, rename and describe commands
  ([#13](https://github.com/leonardo-marziali/llm-wiki/pull/13),
  [`4bab06e`](https://github.com/leonardo-marziali/llm-wiki/commit/4bab06e15ad03df4f912cdd96fdb087ce6d909ab))

- Let the registry rename and re-point a wiki
  ([#13](https://github.com/leonardo-marziali/llm-wiki/pull/13),
  [`4bab06e`](https://github.com/leonardo-marziali/llm-wiki/commit/4bab06e15ad03df4f912cdd96fdb087ce6d909ab))


## v0.5.2 (2026-11-05)

### Bug Fixes

- Accept citations of raw paths with spaces
  ([#12](https://github.com/leonardo-marziali/llm-wiki/pull/12),
  [`ce96116`](https://github.com/leonardo-marziali/llm-wiki/commit/ce961168da30906f95578f320814e93a192db2ac))

### Chores

- Make pyright check the worktree's own source
  ([#12](https://github.com/leonardo-marziali/llm-wiki/pull/12),
  [`ce96116`](https://github.com/leonardo-marziali/llm-wiki/commit/ce961168da30906f95578f320814e93a192db2ac))


## v0.5.1 (2026-11-05)

### Bug Fixes

- Test every supported Python version before publishing
  ([#11](https://github.com/leonardo-marziali/llm-wiki/pull/11),
  [`69b95fb`](https://github.com/leonardo-marziali/llm-wiki/commit/69b95fb17724089598e90fb59500226d2aaf12dc))

### Chores

- Add Python version classifiers ([#10](https://github.com/leonardo-marziali/llm-wiki/pull/10),
  [`074a5f8`](https://github.com/leonardo-marziali/llm-wiki/commit/074a5f8f642773842a7ec25a0849eb91f3eeb34e))


## v0.5.0 (2026-11-05)

### Bug Fixes

- Keep embeds' names when a plain link shares their file name
  ([#9](https://github.com/leonardo-marziali/llm-wiki/pull/9),
  [`073317b`](https://github.com/leonardo-marziali/llm-wiki/commit/073317be54fbd0028f29f84ffac28575405f3d36))

### Documentation

- Explain linked images in the manual and close M8
  ([#9](https://github.com/leonardo-marziali/llm-wiki/pull/9),
  [`073317b`](https://github.com/leonardo-marziali/llm-wiki/commit/073317be54fbd0028f29f84ffac28575405f3d36))

- Explain what upgrading does to plain image links
  ([#9](https://github.com/leonardo-marziali/llm-wiki/pull/9),
  [`073317b`](https://github.com/leonardo-marziali/llm-wiki/commit/073317be54fbd0028f29f84ffac28575405f3d36))

### Features

- Count images a page only links as part of that page
  ([#9](https://github.com/leonardo-marziali/llm-wiki/pull/9),
  [`073317b`](https://github.com/leonardo-marziali/llm-wiki/commit/073317be54fbd0028f29f84ffac28575405f3d36))


## v0.4.0 (2026-11-04)

### Features

- Ask for a git identity in wiki init ([#8](https://github.com/leonardo-marziali/llm-wiki/pull/8),
  [`1c367be`](https://github.com/leonardo-marziali/llm-wiki/commit/1c367bebdce07649b5a5b56b6f8154a1136aa97e))


## v0.3.0 (2026-11-04)

### Bug Fixes

- Keep bundle images safe through failed runs and odd pages
  ([#7](https://github.com/leonardo-marziali/llm-wiki/pull/7),
  [`4c360ef`](https://github.com/leonardo-marziali/llm-wiki/commit/4c360ef3faedf0a6f8411e244dff36f4d413d305))

- Reject an image locator with a mangled name
  ([#7](https://github.com/leonardo-marziali/llm-wiki/pull/7),
  [`4c360ef`](https://github.com/leonardo-marziali/llm-wiki/commit/4c360ef3faedf0a6f8411e244dff36f4d413d305))

### Documentation

- Close M7 with the real-run result ([#7](https://github.com/leonardo-marziali/llm-wiki/pull/7),
  [`4c360ef`](https://github.com/leonardo-marziali/llm-wiki/commit/4c360ef3faedf0a6f8411e244dff36f4d413d305))

- Specify page bundles and plan M7 ([#7](https://github.com/leonardo-marziali/llm-wiki/pull/7),
  [`4c360ef`](https://github.com/leonardo-marziali/llm-wiki/commit/4c360ef3faedf0a6f8411e244dff36f4d413d305))

### Features

- Cite images by name in a page's plan and edit
  ([#7](https://github.com/leonardo-marziali/llm-wiki/pull/7),
  [`4c360ef`](https://github.com/leonardo-marziali/llm-wiki/commit/4c360ef3faedf0a6f8411e244dff36f4d413d305))

- Find the local images a Markdown page links
  ([#7](https://github.com/leonardo-marziali/llm-wiki/pull/7),
  [`4c360ef`](https://github.com/leonardo-marziali/llm-wiki/commit/4c360ef3faedf0a6f8411e244dff36f4d413d305))

- Ingest a page and its images as one source
  ([#7](https://github.com/leonardo-marziali/llm-wiki/pull/7),
  [`4c360ef`](https://github.com/leonardo-marziali/llm-wiki/commit/4c360ef3faedf0a6f8411e244dff36f4d413d305))

- Record a page's images in its manifest entry
  ([#7](https://github.com/leonardo-marziali/llm-wiki/pull/7),
  [`4c360ef`](https://github.com/leonardo-marziali/llm-wiki/commit/4c360ef3faedf0a6f8411e244dff36f4d413d305))


## v0.2.0 (2026-11-03)

### Chores

- Add SonarQube project settings ([#5](https://github.com/leonardo-marziali/llm-wiki/pull/5),
  [`d30cd0c`](https://github.com/leonardo-marziali/llm-wiki/commit/d30cd0ce9db1df2d554bd1d372fdc32f39573a5f))

### Continuous Integration

- Install only wheels and pin build tools in the publish build
  ([#4](https://github.com/leonardo-marziali/llm-wiki/pull/4),
  [`9ce3e17`](https://github.com/leonardo-marziali/llm-wiki/commit/9ce3e174398fcdfbcbeb07251a05f5b789408a07))

### Documentation

- Add PyPI version badges to the README ([#3](https://github.com/leonardo-marziali/llm-wiki/pull/3),
  [`9340bd0`](https://github.com/leonardo-marziali/llm-wiki/commit/9340bd0bfd6ba6708e2ab9d5268b6a91ac5d8b2b))

### Features

- Search several chosen wikis at once ([#6](https://github.com/leonardo-marziali/llm-wiki/pull/6),
  [`8a170ad`](https://github.com/leonardo-marziali/llm-wiki/commit/8a170ad381286435efe8c3a452270abfd5f366dc))


## v0.1.1 (2026-10-30)

### Bug Fixes

- Ignore OS metadata files in new wikis ([#2](https://github.com/leonardo-marziali/llm-wiki/pull/2),
  [`a031722`](https://github.com/leonardo-marziali/llm-wiki/commit/a0317223fb2eb5c2275b40a76605b7cf5f86fc8e))


## v0.1.0 (2026-10-30)

- Initial Release
