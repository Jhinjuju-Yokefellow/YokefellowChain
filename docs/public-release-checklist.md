# Public source release checklist

The repository remains private pending completion of the checks below. Public visibility is a separate administrative action.

- [ ] Review all reachable Git history and branches for credentials using the **Public release secret audit** workflow. The scan prints only rule, location and commit, never the secret. Review each finding; rotate/revoke genuine credentials and sanitize affected history before release. A scanner pass is not a guarantee that all secrets were detected.
- [ ] Review historical Actions logs/artifacts, issue/comment content, commit messages and operator configuration for information that should not be public. A Git-history scan alone does not cover GitHub-hosted logs/artifacts or unreferenced objects. GitHub makes past Actions logs visible when a repository becomes public.
- [ ] Confirm intended outbound license for original Yokefellow contributions. The pinned upstream Cosmos EVM license and NOTICE are retained in `LICENSE` and `NOTICE`. Apache-2.0 is the recommended license for Yokefellow-owned chain code as well; public visibility is not by itself an open-source license grant.
- [ ] Confirm final release details and current website language, but do not imply genesis has occurred.
- [ ] Publish only YokefellowChain. Keep the application and platform repositories private unless separately approved.
- [ ] Confirm public access using an unauthenticated session. Then update the public site and validator instructions to remove private-access language.

No key, credential, private operational configuration or signed production transaction belongs in a public repository. Never suppress a genuine finding to obtain a passing result.
