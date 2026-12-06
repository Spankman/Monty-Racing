"""Agent assignment intake (owner approval 6 Dec 2026, decision 1). Launches nothing.

On a new "[Assignment]" issue from the owner: label it agent:<name> + state:queued, close exact duplicates
opened in the last 24 hours, and post a confirmation with how to start that agent. Daily: flag queued
assignments with no STARTED comment after 24 hours. Agents comment STARTED / DONE / BLOCKED themselves.
See operations/governance/AGENT_ASSIGNMENT_SYSTEM.md.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone

OWNER = 'Spankman'
AGENTS = {'claude': 'Claude', 'codex': 'Codex', 'work': 'Work'}
DUPLICATE_WINDOW = timedelta(hours=24)
NOT_STARTED_AFTER = timedelta(hours=24)


def field(body, label):
    """Value of an issue-form field ('### Label' followed by its text)."""
    m = re.search(r'^###\s+' + re.escape(label) + r'\s*\n+(.*?)(?=^###\s|\Z)', body or '', re.M | re.S)
    value = (m.group(1).strip() if m else '')
    return '' if value == '_No response_' else value


def parse(issue):
    body = issue.get('body') or ''
    agent = field(body, 'Agent').strip().casefold()
    task = field(body, 'Task')
    return dict(agent=agent if agent in AGENTS else None, task=task, priority=field(body, 'Priority') or 'Normal',
                credits=field(body, 'PuntersEdge credit budget') or '0',
                key=hashlib.sha256((agent + '\n' + ' '.join(task.split()).casefold()).encode()).hexdigest()[:16])


def ts(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def launch_text(agent, number, task):
    if agent == 'codex':
        return ("**Start Codex:** comment on this issue (from your account, or ask ChatGPT to post it as you):\n\n"
                f"```\n@codex Monty assignment #{number}: follow AGENTS.md startup, then do the task in this issue. "
                "Comment STARTED with your task link, and DONE or BLOCKED with commits, tests and credits used.\n```")
    if agent == 'claude':
        return ("**Start Claude:** open a Claude session on Monty-Racing and say \"do assignment #%d\". "
                "(Automatic Claude launch is not enabled — owner decision 2.)" % number)
    return ("**Start Work:** in ChatGPT say \"check Monty assignment #%d\". Work has no GitHub trigger." % number)


def intake(issue, open_issues, now):
    """Decide what to do with a newly opened assignment issue. Returns actions (no side effects)."""
    if issue['user']['login'] != OWNER:
        return dict(action='ignore', reason='not opened by the owner')
    a = parse(issue)
    if not a['agent'] or not a['task']:
        return dict(action='reject', comment='This assignment needs an Agent (Claude, Codex or Work) and a Task.')
    for other in open_issues:
        if other['number'] == issue['number'] or other['user']['login'] != OWNER:
            continue
        if now - ts(other['created_at']) > DUPLICATE_WINDOW:
            continue
        if parse(other)['key'] == a['key']:
            return dict(action='duplicate', of=other['number'],
                        comment=f"Duplicate of #{other['number']} (same agent and task within 24 h) — closing so it can't run twice.")
    return dict(action='queue', labels=[f"agent:{a['agent']}", 'state:queued'],
                comment=(f"Queued for **{AGENTS[a['agent']]}** · priority {a['priority']} · credit budget {a['credits']}.\n\n"
                         + launch_text(a['agent'], issue['number'], a['task'])
                         + "\n\nThe agent must comment **STARTED** when it begins and **DONE** or **BLOCKED** when it finishes. "
                           "If nothing starts within 24 hours this issue is flagged."))


def started(comments):
    return any(re.match(r'\s*\**\s*STARTED\b', c.get('body') or '', re.I) for c in comments)


def stale(issue, comments, now):
    labels = {l['name'] for l in issue.get('labels', [])}
    return ('state:queued' in labels and 'state:not-started' not in labels and not started(comments)
            and now - ts(issue['created_at']) > NOT_STARTED_AFTER)


def gh(*args, data=None):
    out = subprocess.run(['gh', 'api', *args], input=json.dumps(data) if data is not None else None,
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout) if out.stdout.strip() else None


def main():
    repo = os.environ['GITHUB_REPOSITORY']
    now = datetime.now(timezone.utc)
    for name, colour in [('agent-assignment', '5319e7'), ('agent:claude', 'd4c5f9'), ('agent:codex', 'c2e0c6'),
                         ('agent:work', 'fef2c0'), ('state:queued', 'ededed'), ('state:not-started', 'e99695')]:
        subprocess.run(['gh', 'label', 'create', name, '--color', colour, '--repo', repo], capture_output=True)
    if os.environ.get('GITHUB_EVENT_NAME') == 'issues':
        event = json.load(open(os.environ['GITHUB_EVENT_PATH']))
        issue = event['issue']
        open_issues = gh(f'repos/{repo}/issues?labels=agent-assignment&state=open&per_page=100')
        decision = intake(issue, open_issues, now)
        n = issue['number']
        if decision.get('comment'):
            gh(f'repos/{repo}/issues/{n}/comments', '--input', '-', data=dict(body=decision['comment']))
        if decision['action'] == 'queue':
            gh(f'repos/{repo}/issues/{n}/labels', '--input', '-', data=dict(labels=decision['labels']))
        if decision['action'] == 'duplicate':
            gh('-X', 'PATCH', f'repos/{repo}/issues/{n}', '--input', '-', data=dict(state='closed', state_reason='not_planned'))
        print(json.dumps(dict(issue=n, **{k: v for k, v in decision.items() if k != 'comment'})))
        return 0
    for issue in gh(f'repos/{repo}/issues?labels=state:queued&state=open&per_page=100'):
        comments = gh(f"repos/{repo}/issues/{issue['number']}/comments?per_page=100")
        if stale(issue, comments, now):
            gh(f"repos/{repo}/issues/{issue['number']}/comments", '--input', '-',
               data=dict(body='⚠️ Not started after 24 hours — no STARTED comment from the agent. Relaunch it or close this assignment.'))
            gh(f"repos/{repo}/issues/{issue['number']}/labels", '--input', '-', data=dict(labels=['state:not-started']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
