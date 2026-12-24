# Changelog

## [0.1.0a1](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.1.0a1) (2026-12-24)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.9a1...0.1.0a1)

**Merged pull requests:**

- feat: keep the changes of two processes that write at the same time [\#51](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/51) ([openvoiceos-bot](https://github.com/openvoiceos-bot))
- docs: README, docs index, navigation and agent hints [\#45](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/45) ([openvoiceos-bot](https://github.com/openvoiceos-bot))

## [0.0.9a1](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.9a1) (2026-12-24)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.8a1...0.0.9a1)

**Merged pull requests:**

- fix: treat an empty encrypted store as a first start [\#50](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/50) ([openvoiceos-bot](https://github.com/openvoiceos-bot))

## [0.0.8a1](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.8a1) (2026-12-23)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.7a2...0.0.8a1)

**Closed issues:**

- A damaged clients.json loads as empty and the next commit overwrites it [\#44](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/issues/44)
- JsonDB.sync\(\) raises DatabaseNotCommitted when the store file does not exist [\#42](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/issues/42)
- A running server still accepts a revoked key from the JSON store [\#41](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/issues/41)

**Merged pull requests:**

- fix: apply revokes from another process and keep a damaged client store [\#46](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/46) ([openvoiceos-bot](https://github.com/openvoiceos-bot))

## [0.0.7a2](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.7a2) (2026-11-13)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.7a1...0.0.7a2)

**Merged pull requests:**

- Update dependency python to 3.15 [\#37](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/37) ([renovate[bot]](https://github.com/apps/renovate))

## [0.0.7a1](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.7a1) (2026-11-13)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.6a1...0.0.7a1)

**Merged pull requests:**

- fix\(tests\): drop tests/\_\_init\_\_.py so build\_tests imports the wheel [\#36](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/36) ([openvoiceos-bot](https://github.com/openvoiceos-bot))

## [0.0.6a1](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.6a1) (2026-09-13)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.5a4...0.0.6a1)

**Closed issues:**

- allow-msg grant is silently reverted by the running server [\#33](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/issues/33)

**Merged pull requests:**

- fix: json-db commit no longer erases a concurrent consumer's write [\#34](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/34) ([openvoiceos-bot](https://github.com/openvoiceos-bot))

## [0.0.5a4](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.5a4) (2026-09-07)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.5a3...0.0.5a4)

**Merged pull requests:**

- docs: fix migrate-db example that migrates away from this backend [\#29](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/29) ([JarbasAl](https://github.com/JarbasAl))

## [0.0.5a3](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.5a3) (2026-09-07)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.5a2...0.0.5a3)

**Merged pull requests:**

- test: accept-and-drop removed crypto\_key in e2e adapter [\#30](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/30) ([JarbasAl](https://github.com/JarbasAl))

## [0.0.5a2](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.5a2) (2026-09-02)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.5a1...0.0.5a2)

**Merged pull requests:**

- test: fix e2e cache-invalidation helper to call invalidate\_user [\#27](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/27) ([JarbasAl](https://github.com/JarbasAl))

## [0.0.5a1](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.5a1) (2026-09-02)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.4a7...0.0.5a1)

**Merged pull requests:**

- fix: key JSON client records by str\(client\_id\) so id lookups survive reload [\#25](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/25) ([JarbasAl](https://github.com/JarbasAl))

## [0.0.4a7](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.4a7) (2026-08-15)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.4a6...0.0.4a7)

**Merged pull requests:**

- docs: add AGENTS.md with per-repo agent conventions [\#23](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/23) ([JarbasAl](https://github.com/JarbasAl))

## [0.0.4a6](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.4a6) (2026-08-10)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.4a5...0.0.4a6)

## [0.0.4a5](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.4a5) (2026-08-10)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.4a4...0.0.4a5)

## [0.0.4a4](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.4a4) (2026-08-10)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.4a3...0.0.4a4)

**Merged pull requests:**

- chore\(ci\): drop the broken, redundant Dependabot config [\#19](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/19) ([JarbasAl](https://github.com/JarbasAl))
- Update actions/setup-python action to v7 [\#16](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/16) ([renovate[bot]](https://github.com/apps/renovate))
- Update dependency python to 3.14 [\#9](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/9) ([renovate[bot]](https://github.com/apps/renovate))

## [0.0.4a3](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.4a3) (2026-07-31)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.4a2...0.0.4a3)

**Merged pull requests:**

- docs: rewrite README in Simplified Technical English [\#17](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/17) ([JarbasAl](https://github.com/JarbasAl))

## [0.0.4a2](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.4a2) (2026-07-04)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.4a1...0.0.4a2)

**Merged pull requests:**

- Update actions/checkout action to v7 [\#12](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/12) ([renovate[bot]](https://github.com/apps/renovate))

## [0.0.4a1](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.4a1) (2026-06-25)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.3a2...0.0.4a1)

**Merged pull requests:**

- fix: require json\_database\>=1.0.0a1 to avoid duplicate plugin entry point [\#13](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/13) ([JarbasAl](https://github.com/JarbasAl))

## [0.0.3a2](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.3a2) (2026-06-05)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.3a1...0.0.3a2)

**Merged pull requests:**

- docs: zero-to-hero README and docs coverage [\#10](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/10) ([JarbasAl](https://github.com/JarbasAl))

## [0.0.3a1](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/tree/0.0.3a1) (2026-06-05)

[Full Changelog](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/compare/0.0.2...0.0.3a1)

**Merged pull requests:**

- test\(e2e\): migration → policy → session \(real JsonDB through hivescope\) [\#7](https://github.com/JarbasHiveMind/hivemind-json-db-plugin/pull/7) ([JarbasAl](https://github.com/JarbasAl))



\* *This Changelog was automatically generated by [github_changelog_generator](https://github.com/github-changelog-generator/github-changelog-generator)*
