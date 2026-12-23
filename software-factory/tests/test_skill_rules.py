"""Static checks: the prompts stay wired to the state script, the guard and each other."""
import json
import os
import re
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "skills", "factory", "scripts"))
import factory  # noqa: E402


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class SkillRulesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skill = read("skills", "factory", "SKILL.md")

    def test_every_F_command_exists(self):
        sub = factory.build_parser()._subparsers._group_actions[0].choices
        used = set(re.findall(r"`F ([a-z][a-z-]+)", self.skill))
        self.assertTrue(used)
        self.assertEqual(used - set(sub), set(), "SKILL.md uses unknown factory.py commands")

    def _issue_section(self):
        return self.skill.split("### `issue <N>`")[1].split("### `run`")[0]

    def test_issue_command_listed(self):
        self.assertIn('"/factory issue <N>"', self.skill.split("---")[1])

    def test_issue_command_steps_in_order(self):
        s = self._issue_section()
        order = ["gh issue view <N>", "in-progress", "AskUserQuestion", "**Grill**",
                 "F add --id <id>", "--imported", "run `run`"]
        idx = [s.index(x) for x in order]
        self.assertEqual(idx, sorted(idx))
        self.assertIn("Source: #<N>", s)
        self.assertIn("blocked by", s)

    def test_issue_ids_and_plan_dirs_never_collide(self):
        s = self._issue_section()
        self.assertIn("-r2", s)                          # re-import after a closed/merged job
        self.assertIn("factory/plans/<id>/decisions.md", s)
        self.assertIn("--plan <id>", s)
        self.assertNotIn("factory/plans/<slug>/", s)

    def test_issue_blockers_before_grill_labels_just_before_add(self):
        s = self._issue_section()
        idx = [s.index(x) for x in ('"blocked by"', "**Grill**",
                                    "--add-label factory,in-progress", "F add --id")]
        self.assertEqual(idx, sorted(idx))

    def test_feature_body_replace_excludes_imported(self):
        spec = self.skill.split("**Spec.** (stage `spec`")[1].split("*Design needed?*")[0]
        self.assertIn("For a single `<feature>` job (not imported)", spec)

    def test_imported_body_is_appended_not_replaced(self):
        spec = self.skill.split("**Spec.** (stage `spec`")[1].split("*Design needed?*")[0]
        for x in ("<!-- factory:spec:start -->", "<!-- factory:spec:end -->",
                  "imported", "only the text between the markers"):
            self.assertIn(x, spec)
        self.assertIn("ticket.md", spec)
        self.assertIn("without the factory block", spec)

    def test_every_command_documented(self):
        sub = factory.build_parser()._subparsers._group_actions[0].choices
        for name in sub:
            self.assertIn("`F %s" % name, self.skill, name)

    def test_ci_gate_runs_before_the_review_round_opens(self):
        rnd = self.skill.split("**Review round N** (start N=1")[1].split("**Base moved**")[0]
        self.assertLess(rnd.index("**CI gate** at `$SHA`"), rnd.index("F round-start <id> --sha $SHA"))
        # a head that moved after an approval: back to build before the gate, approval cleared
        self.assertLess(rnd.index("`approve` or `pr-open`"), rnd.index("**CI gate** at `$SHA`"))
        gate = self.skill.split("**CI gate** (`ci_gate(job)`")[1].split("**Approve.**")[0]
        self.assertIn("F ci <id> --sha", gate)
        self.assertNotIn("F round-set <id> ci", self.skill)  # one way to record CI
        self.assertIn("MAX_CI_FIXES = 3", self.skill)
        self.assertNotIn("or a CI failure sent to the builder", self.skill)  # it uses no round now
        # every path to a round goes through step 1 — round-start refuses without a green `F ci`
        for m in re.finditer(r"`F round-start <id> --sha <new head>[^`]*`", self.skill):
            self.assertIn("CI gate", self.skill[max(0, m.start() - 200):m.start()])
        self.assertNotIn("--reason '", self.skill)  # `--reason=…`: a reason may start with a dash
        # several CI failures can land in one round folder: each one is kept for the approver
        self.assertNotIn("overwrite on a later failure", self.skill)
        self.assertIn("append", gate)
        self.assertIn("every block", read("agents", "approver.md"))
        self.assertIn("last block", read("agents", "builder.md"))
        # a job flagged before its code was reviewed can only be reworked, never approved
        flag = self.skill.split("### Flagging")[1].split("### `approve")[0]
        self.assertIn("no review round", flag)

    def test_stages_match_script_and_dashboard(self):
        dash = read("skills", "factory", "templates", "dashboard.html")
        for stage in factory.STAGES:
            self.assertIn(stage, self.skill)
            self.assertIn('["%s"' % stage, dash)

    def test_no_hand_written_board(self):
        self.assertNotIn("Rewrite the whole file", self.skill)
        self.assertNotIn("json.tool", self.skill)
        self.assertNotIn("3-digit", self.skill)

    def test_merge_is_pinned(self):
        self.assertIn("--match-head-commit", self.skill)
        self.assertNotIn("`gh pr merge <pr> --squash --delete-branch`", self.skill)

    def test_run_lock_and_andon(self):
        for needle in ("F lock run acquire", "F lock run release", "F halt set", "risk_globs", "no_ci"):
            self.assertIn(needle, self.skill)

    def test_agents_exist_for_every_spawn(self):
        names = set(re.findall(r"`(planner|spec-writer|ux-designer|builder|reviewer-[a-z]+|ux-tester|approver)`", self.skill))
        for n in names:
            self.assertTrue(os.path.exists(os.path.join(ROOT, "agents", n + ".md")), n)
        for r in factory.REVIEWERS:
            self.assertIn("reviewer-" + r, names)

    def test_orchestrator_agent_defers_to_the_skill(self):
        text = read("agents", "orchestrator.md")
        self.assertIn("name: orchestrator", text)
        self.assertNotIn("\ntools:", text)  # needs Agent, SendMessage, AskUserQuestion, Skill …
        self.assertIn("/software-factory:factory", text)
        sub = factory.build_parser()._subparsers._group_actions[0].choices
        used = set(re.findall(r"`F ([a-z][a-z-]+)", text))
        self.assertLessEqual({"merge-check", "stuck", "show"}, used)
        self.assertEqual(used - set(sub), set(), "orchestrator.md uses unknown factory.py commands")
        self.assertIn("git worktree list", text)  # factory/ lives only in the main checkout
        self.assertIn("Without `F`", text)  # no merge or board change before the skill loads
        self.assertIn("orchestrator agent", self.skill)  # guard scope stays documented

    def test_design_stage_is_wired(self):
        self.assertIn("ux-designer", self.skill)
        for cmd in ("ux-design-approve", "ux-design-rework", "ux-design-waive"):
            self.assertIn("### `%s" % cmd, self.skill)
            self.assertIn(cmd, read("agents", "orchestrator.md"))
        for label in ("needs-ux-design", "ux-design-review", "ux-design-approved"):
            self.assertIn(label, self.skill)
        self.assertIn("ux_design_system:", self.skill)  # setup writes it into the profile
        designer = read("agents", "ux-designer.md")
        for needle in ("UX-DESIGN: READY | CONFLICT | OPEN QUESTIONS", "{{DESIGN_HTML_URL}}",
                       "UX design system job: yes", "ux-design-peers"):
            self.assertIn(needle, designer)
        self.assertIn("{{DESIGN_HTML_URL}}", self.skill)
        # one artifact per ticket, bound by slug in board + issue marker + page meta
        for needle in ("factory:ux-design-artifact", "`F ux-design-artifact", "read_artifact",
                       "never by searching titles", "shared_live", "read_comments"):
            self.assertIn(needle, self.skill)
        for meta in ("factory:repo", "factory:issue", "factory:job", "factory:round",
                     "factory:spec-sha"):
            self.assertIn(meta, designer)
            self.assertIn("factory:", self.skill)
        self.assertIn("#screen-", designer)  # bare #settings etc. are reserved by the viewer
        self.assertIn("UX design system job:", self.skill)
        self.assertTrue(factory.VERDICT_RE["ux-design"].match("UX-DESIGN: OPEN QUESTIONS"))
        builder = read("agents", "builder.md")
        self.assertIn("UX-DESIGN-GAP", builder)
        self.assertIn("UX-DESIGN-GAP", self.skill)
        for agent in ("builder", "reviewer-code", "ux-tester", "approver"):
            self.assertIn("ux-design.md", read("agents", agent + ".md"), agent)
        planner = read("agents", "planner.md")
        self.assertIn("T0: UX design system", planner)
        self.assertIn("Screens:", planner)
        self.assertIn("Screens:", read("agents", "spec-writer.md"))

    def test_reviewers_do_not_run_the_suite(self):
        for r in ("code", "security"):
            text = read("agents", "reviewer-%s.md" % r)
            self.assertIn("tests.txt", text)
            self.assertIn("delta", text)
            self.assertNotIn("you may run tests", text)

    def test_no_separate_ux_reviewer(self):
        self.assertFalse(os.path.exists(os.path.join(ROOT, "agents", "reviewer-ux.md")))
        texts = [self.skill, read("README.md"),
                 read("skills", "factory", "templates", "README.md"),
                 read("skills", "factory", "templates", "dashboard.html"),
                 read(".claude-plugin", "plugin.json")]
        if os.path.exists(os.path.join(ROOT, ".claude-plugin", "marketplace-entry.json")):
            texts.append(read(".claude-plugin", "marketplace-entry.json"))  # regen deletes it after a merge
        texts += [read("agents", n) for n in sorted(os.listdir(os.path.join(ROOT, "agents")))]
        for text in texts:
            self.assertNotIn("reviewer-ux", text)
            self.assertNotIn("review-ux", text)
            self.assertNotIn("UX reviewer", text)
            self.assertNotRegex(text, r"(?i)four (PASS )?review|all four|four parallel|4 parallel")
        code = read("agents", "reviewer-code.md")
        self.assertIn("## UX", code)  # the code reviewer now owns the static UX checks
        for needle in ("recoverable", "defaults", "contrast", "hierarchy", "typography", "responsive"):
            self.assertIn(needle, code)  # nothing the UX reviewer checked is left without an owner
        self.assertIn("prototype/UI.md", code)
        self.assertIn("CLI output", code)  # formatting has an owner when the ux-tester is SKIPPED
        self.assertIn("design-system misuse", code)  # a blocker under an approved ux-design.md

    def test_round_inputs_are_precomputed(self):
        for name in ("diff.patch", "diffstat.txt", "files.txt", "log.txt", "fix-diff.patch"):
            self.assertIn(name, self.skill)
        for r in factory.REVIEWERS:
            text = read("agents", "reviewer-%s.md" % r)
            self.assertIn("diffstat.txt", text, r)
            self.assertIn("fix-diff.patch", text, r)
            # reviewers read the precomputed files instead of re-running the diffs
            self.assertNotIn("git diff <base>...<Head>", text, r)
            self.assertNotIn("git diff <Previous round head>..<Head>", text, r)
            self.assertNotIn("git log --reverse --stat", text, r)
        self.assertIn("log.txt", read("agents", "reviewer-code.md"))
        adv = read("agents", "reviewer-adversary.md")
        do_not_read = adv[adv.index("**Do not read**"):].split("\n- ")[0]
        self.assertIn("log.txt", do_not_read)  # commit messages are builder claims

    def test_adversary_is_sized_to_the_change(self):
        adv = read("agents", "reviewer-adversary.md")
        approver = read("agents", "approver.md")
        self.assertIn("effort: high", adv)
        self.assertNotIn("xhigh", adv)
        self.assertIn("two new attacks", adv)  # lighter delta rounds
        self.assertNotIn("three new", adv)
        # delta rounds need not re-cover ACs; a full round does (the code may have been rewritten)
        self.assertIn("AC attack coverage since the last `full` round counts", adv)
        self.assertIn("Last full round: <n>", self.skill)  # the adversary is told which round that was
        self.assertIn("`Last full round: <n>` in your prompt", adv)
        self.assertIn("In\n  a `full` round every AC needs an attack in this round", adv)
        self.assertIn("in the last `full` round or a round after it", approver)
        self.assertNotIn("attack in some round", approver)
        self.assertIn("callers of anything in `fix-diff.patch`", adv)  # fix regressions stay in scope
        self.assertIn("Small change never applies", adv)  # epic mode has no diffstat
        # one orchestrator-computed value decides the floor, for adversary and approver alike
        self.assertIn("--numstat", self.skill)
        self.assertIn("small-change: yes|no", self.skill)
        self.assertIn("Small change: <yes|no>", self.skill)
        self.assertIn("Small change: yes", adv)
        self.assertIn("small-change: yes", approver)
        floor = re.compile(r"full mode: (\w+)\b.*?one per AC, at least (\w+).*?delta mode: (\w+) new", re.S)
        a, b = floor.search(adv), floor.search(approver)
        self.assertTrue(a and b)
        self.assertEqual([w.replace("attacks", "").strip() for w in a.groups()], list(b.groups()))

    def test_approver_is_fast_and_reads_preflight(self):
        appr = read("agents", "approver.md")
        self.assertIn("effort: high", appr)
        self.assertNotIn("xhigh", appr)
        self.assertIn("preflight.txt", appr)
        self.assertIn("diff.patch", appr)  # the whole change, precomputed
        # deterministic facts come from preflight: no gh calls, no second suite run when CI exists
        self.assertNotIn("gh pr", appr)
        self.assertNotIn("Run the test command in the worktree yourself. Must be green.", appr)
        self.assertIn("`ci: none`", appr)  # the one case it still runs the tests
        self.assertNotIn("every `round-*/` file", appr)
        self.assertIn("Mode: notes", appr)
        sub = factory.build_parser()._subparsers._group_actions[0].choices
        for cmd in ("preflight", "agent-start", "agent-end"):
            self.assertIn(cmd, sub)
            self.assertIn("`F %s" % cmd, self.skill)
        for needle in ("preflight.txt", "Mode: notes", "Mode: decide"):
            self.assertIn(needle, self.skill)
        # preflight vouches for the PR, not the local checkout the approver reads and tests in
        self.assertIn("git -C .worktrees/<id> rev-parse HEAD", appr)
        self.assertIn("worktree is not at Head", appr)
        self.assertIn("compare it with preflight's `head:` line", appr)  # full sha on both sides
        self.assertIn("re-run what it\n   says would settle it only when the worktree is at `Head`", appr)
        # GitHub still computing mergeability is a retry, not a conflict
        self.assertRegex(self.skill, r"mergeable `UNKNOWN` → stay in `approve`")
        # notes mode still reads the approver's verdict back onto the board
        notes = self.skill.split("**`mode: notes`**")[1].split("**`mode: decide`**")[0]
        self.assertIn("F verdict factory/jobs/<id>/decision.md --kind decision", notes)
        self.assertIn("approver ESCALATE:", notes)
        self.assertIn("no valid decision.md", notes)
        self.assertIn("design approval", notes)
        self.assertIn("cannot read the code at Head", appr)  # never judge files from another commit
        self.assertIn('PR mergeability unknown > 30 min', self.skill)  # UNKNOWN is a bounded wait
        self.assertIn("`gh pr view` once more in this pass", self.skill)  # no full pass lost to UNKNOWN
        # no extra review rounds for theme nits when no design was approved
        self.assertIn("so is a hard-coded colour, spacing or font\nwhen there is no `ux-design.md`",
                      read("agents", "reviewer-code.md"))
        # free text from agent files never goes into a double-quoted shell argument
        self.assertIn("Never paste it inside double quotes", self.skill)
        self.assertNotRegex(self.skill, r'"(note|ciReason)=<')
        self.assertNotIn('--note "<', self.skill)
        # one approver only: no shadow run anywhere
        self.assertNotIn("shadow", sub)
        for text in (appr, self.skill, read("skills", "factory", "scripts", "factory.py")):
            self.assertNotIn("shadow", text.lower())

    def test_builder_and_approver_contracts(self):
        self.assertIn("SPEC-GAP", read("agents", "builder.md"))
        self.assertIn("SPEC-GAP", self.skill)
        self.assertIn("Commit: <Head sha>", read("agents", "approver.md"))
        self.assertIn("Epic mode", read("agents", "reviewer-adversary.md"))

    def test_conflict_contract(self):
        builder = read("agents", "builder.md")
        self.assertIn('"Resolving conflicts"', self.skill)
        self.assertIn("## Resolving conflicts", builder)
        self.assertIn("conflict fix", builder)
        self.assertIn("zdiff3", builder)
        self.assertIn("conflict fix", read("agents", "reviewer-code.md"))

    def test_force_pushes_are_safe(self):
        for text in (self.skill, read("agents", "builder.md")):
            for m in re.finditer(r"force-with-lease[^`\n]*", text):
                self.assertIn("--force-if-includes", m.group(0), m.group(0))

    def test_prompts_only_use_pushes_the_guard_allows(self):
        sys.path.insert(0, os.path.join(ROOT, "hooks"))
        import guard
        found = 0
        for text in (self.skill, read("agents", "builder.md")):
            for cmd in re.findall(r"`(git(?: -C \S+)? push[^`]*)`", text.replace("\n", " ")):
                cmd = re.sub(r"\s+", " ", cmd)
                if cmd in ("git push", "git push --force", "git push origin main"):
                    continue  # quoted as forbidden
                found += 1
                self.assertIsNone(guard.check(cmd.replace("<", "").replace(">", ""), True), cmd)
        self.assertGreater(found, 3)

    def test_plain_writing_only_for_human_read_text(self):
        self.assertIn("name: plain-writing", read("skills", "factory", "library", "plain-writing", "SKILL.md"))
        self.assertIn("plain-writing/SKILL.md", self.skill)
        for name in ("spec-writer", "planner", "ux-designer", "builder", "approver", "ux-tester",
                     "reviewer-adversary"):
            self.assertIn("plain-writing/SKILL.md", read("agents", name + ".md"), name)
        for name in ("reviewer-code", "reviewer-security"):
            self.assertNotIn("plain-writing", read("agents", name + ".md"), name)

    def _setup_para(self, title):
        """One bold-titled paragraph of setup step 4, up to the next bold title."""
        body = self.skill.split("**%s**" % title, 1)[1]
        return re.split(r"\n\s+\*\*[A-Z][^*]+\*\*", body, 1)[0]

    def test_profile_has_quality_gate_fields(self):
        profile = self.skill.split("# Repo profile")[1].split("```")[0]
        for field in ("lint:", "typecheck:", "coverage:", "git_hooks:"):
            self.assertRegex(profile, r"\n\s+" + field, field)
        self.assertIn("default 80% lines", profile)
        self.assertIn("pending factory/setup PR #<n>", profile)

    def test_builder_runs_quality_gate_before_every_push(self):
        b = read("agents", "builder.md")
        section = b.split("## Quality gate\n", 1)[1].split("\n## ", 1)[0]
        for cmd in ("`lint`", "`typecheck`", "`coverage`", "`install`"):
            self.assertIn(cmd, section, cmd)
        self.assertIn("before every push", section)
        self.assertIn("never push a red gate", section)
        self.assertIn("never loosen", section)
        self.assertIn("on every resume", section)
        self.assertIn("waiver", section)
        self.assertIn("GATE-BLOCKED", section)
        for out in ("## Quality gate", "## Gate waivers"):
            self.assertIn(out, b.split("## Output")[1], out)
        self.assertIn("GATE-BLOCKED", b.split("Reply with one line")[1])
        self.assertIn("push nothing", b.split("Push everything you commit")[1].split("\n- ")[0])

    def test_suppression_lists_agree(self):
        marks = ("noqa", "type: ignore", "@ts-ignore", "@ts-expect-error", "eslint-disable",
                 "pragma: no cover", "#pragma warning disable", "[ExcludeFromCodeCoverage]", "NOSONAR")
        for name in ("builder", "reviewer-code", "approver"):
            text = read("agents", name + ".md")
            for m in marks:
                self.assertIn("`%s`" % m, text, (name, m))
            self.assertIn("## Gate waivers", text, name)

    def test_gate_blocked_routes_on_any_reply(self):
        self.assertIn("Reply `GATE-BLOCKED", self.skill)
        rule = self.skill.split("Reply `GATE-BLOCKED")[1].split("\n   - ")[0]
        self.assertIn("on any builder reply", rule)
        self.assertIn("flag", rule)
        flag = self.skill.split("### Flagging")[1].split("\n### ")[0]
        self.assertIn("No PR yet", flag)
        self.assertIn("waiver", flag)

    def test_round_runs_quality_gate(self):
        step = self.skill.split("2. *Tests, once.*")[1].split("3. *Inputs, once")[0]
        for cmd in ("`lint`", "`typecheck`", "`coverage`"):
            self.assertIn(cmd, step, cmd)
        self.assertIn("0 only when every command exited 0", re.sub(r"\s+", " ", step))
        epic = self.skill.split("epic-tests.txt`")[0].rsplit("\n1. ", 1)[1]
        for cmd in ("`lint`", "`typecheck`", "`coverage`"):
            self.assertIn(cmd, epic, cmd)
        approver = read("agents", "approver.md")
        self.assertIn("every `exit:` line is `exit: 0`", approver)
        self.assertIn("`lint` and `typecheck` in the worktree yourself", approver.replace("\n   ", " "))

    def test_setup_recommends_gate_tools_per_stack(self):
        gate = self._setup_para("Quality gate")
        for tool in ("ruff check", "mypy", "--cov=<package>", "eslint", "tsc --noEmit",
                     "@vitest/coverage-v8", "dotnet format <sln> --verify-no-changes",
                     "-warnaserror", "/p:ThresholdStat=total", "coverlet.msbuild"):
            self.assertIn(tool, gate, tool)
        self.assertIn("Any other stack", gate)
        self.assertIn("WebSearch", gate)
        self.assertIn("check-only", gate)
        self.assertIn("factory/setup", gate)
        verify = self._setup_para("Verify each command")
        for x in ("status --porcelain", ".gitignore", "coverage figure", "--add-noqa",
                  "--suppress-all", "minus 2 points", "AskUserQuestion"):
            self.assertIn(x, verify, x)

    def test_setup_offers_git_hooks(self):
        setup = self._setup_para("Git hooks")
        for found in (".husky", ".pre-commit-config.yaml", "lefthook", "core.hooksPath", ".git/hooks"):
            self.assertIn(found, setup, found)
        self.assertIn("AskUserQuestion", setup)
        pre_commit = setup.split("- pre-commit = ")[1].split("\n   - pre-push")[0]
        self.assertIn("secret scan", pre_commit)
        for gate in ("`lint`", "`typecheck`", "`coverage`"):
            self.assertNotIn(gate, pre_commit, gate)
            self.assertIn(gate, setup.split("- pre-push = ")[1].split("\n")[0], gate)
        self.assertIn("gitleaks git --pre-commit --staged", setup)
        self.assertNotIn("gitleaks protect", self.skill)
        self.assertIn("`red` commit", setup)
        self.assertIn("--allow-missing-config", setup)
        self.assertIn("flag it for human review", setup)
        self.assertIn("pending factory/setup PR #<n>", setup)
        merged = self._setup_para("Setup PR merged")
        for x in ("pre-commit install", "core.hooksPath .githooks", "pending", "never open a second"):
            self.assertIn(x, merged, x)
        self.assertIn("**Pending setup.**", self.skill.split("### `run`")[1].split("2. **Promote.**")[0])

    def test_gate_and_hook_configs_are_risk_paths(self):
        profile = self.skill.split("# Repo profile")[1].split("```")[0]
        for g in ("**/ruff.toml", "**/.coveragerc", "**/eslint.config.*", ".husky/**",
                  ".pre-commit-config.yaml"):
            self.assertIn(g, profile, g)

    def test_rework_without_pr_opens_it(self):
        rework = self.skill.split("### `rework <job-id> <note>`")[1].split("\n## ")[0]
        self.assertIn("No PR yet", rework)
        self.assertIn("open the PR", rework)
        self.assertIn("F set <id> pr=<n>", rework)
        b = read("agents", "builder.md")
        self.assertIn("no PR yet", b.split("On later rounds (resumed)")[1].split("\n- ")[0])

    def test_gate_blocked_with_pr_offers_only_rework(self):
        flag = self.skill.split("### Flagging")[1].split("\n### ")[0]
        self.assertIn("A `GATE-BLOCKED` job", flag)
        self.assertIn("only `/factory rework", flag.split("A `GATE-BLOCKED` job")[1])

    def test_waiver_lives_in_round_folder(self):
        for name in ("builder", "reviewer-code", "approver"):
            text = read("agents", name + ".md")
            self.assertNotIn("`human-note.md` in the job folder", text, name)
        self.assertIn("round-*/human-note.md", read("agents", "builder.md"))

    def test_spec_required_gate_changes_and_baselines_are_not_loosening(self):
        for name in ("builder", "reviewer-code", "approver"):
            text = read("agents", name + ".md").replace("\n", " ")
            for x in ("spec.md", "new against the base", "eslint-suppressions.json"):
                self.assertIn(x, text, (name, x))
        self.assertIn("--pass-on-unpruned-suppressions", self._setup_para("Verify each command"))

    def test_pending_marker_carries_its_command(self):
        profile = self.skill.split("# Repo profile")[1].split("```")[0]
        self.assertIn("pending factory/setup PR #<n>: <cmd>", profile)
        merged = self._setup_para("Setup PR merged")
        for x in ("only the fields that name that PR", "verify", "promoted after", "rebase"):
            self.assertIn(x, merged, x)
        hooks = self._setup_para("Git hooks")
        self.assertIn("never a pending one", hooks)
        self.assertIn("pending #<issue>: <cmd>", self.skill)
        build = self.skill.split("**Build.** `F transition <id> build`")[1].split("\n   - Reply")[0]
        self.assertIn("Gate:", build)
        self.assertIn("Gate:", read("agents", "builder.md"))

    def test_every_worktree_that_pushes_runs_install(self):
        self.assertIn("worktree that pushes", self._setup_para("Git hooks"))

    def test_gate_change_check_is_on_tracked_files_and_stops_the_run(self):
        step = self.skill.split("2. *Tests, once.*")[1].split("3. *Inputs, once")[0]
        self.assertIn("diff HEAD", step)
        self.assertNotIn("status --porcelain", step)
        self.assertIn("stop the run", step)
        epic = self.skill.split("Each ticket was verified alone")[1].split("\n2. Spawn")[0]
        self.assertIn("diff HEAD", epic)

    def test_dotnet_several_test_projects(self):
        self.assertIn("several test projects", self._setup_para("Quality gate"))

    def test_conflict_resolution_runs_the_gate(self):
        b = read("agents", "builder.md")
        step5 = b.split("## Resolving conflicts")[1].split("\n5. ")[1].split("\n6. ")[0]
        self.assertIn("quality gate", step5)

    def test_spec_asked_setting_change_always_reaches_a_human(self):
        for name in ("builder", "reviewer-code", "approver"):
            self.assertNotIn("a risk path, so a human still sees it",
                             re.sub(r"\s+", " ", read("agents", name + ".md")), name)
        self.assertIn("regardless of path", re.sub(r"\s+", " ", read("agents", "approver.md")))

    def test_make_it_green_command_runs_in_the_round_too(self):
        step = self.skill.split("2. *Tests, once.*")[1].split("3. *Inputs, once")[0]
        self.assertIn("pending #<N>: <cmd>", step)
        self.assertIn("and its `Gate:` line", self.skill)

    def test_pending_fill_rebases_jobs_without_a_builder(self):
        merged = self._setup_para("Setup PR merged")
        self.assertIn("no builder yet", merged)

    def test_gate_check_needs_a_clean_tree_and_resumes(self):
        step = re.sub(r"\s+", " ", self.skill.split("2. *Tests, once.*")[1].split("3. *Inputs, once")[0])
        self.assertIn("not empty before", step)
        self.assertIn("the next `run`", step)

    def test_kept_suppressions_and_excluded_scopes(self):
        rc = re.sub(r"\s+", " ", read("agents", "reviewer-code.md"))
        self.assertIn("same rule", rc)
        self.assertIn("excluded scope", rc)

    def test_setup_branch_worktree_and_red_commit_warning(self):
        self.assertIn(".worktrees/factory-setup", self.skill)
        run = self.skill.split("### `run`")[1].split("2. **Promote.**")[0]
        self.assertIn("red-commits-blocked", run)

    def test_plugin_manifest(self):
        m = json.loads(read(".claude-plugin", "plugin.json"))
        self.assertEqual(m["name"], "software-factory")
        self.assertRegex(m["version"], r"^\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
