# Nine Lives

![tag:innovationlab](https://img.shields.io/badge/innovationlab-3D8BD3)
![tag:hackathon](https://img.shields.io/badge/hackathon-5F43F1)

**[▶ Watch the demo video (2:13)](https://cdn.jsdelivr.net/gh/swarnimsandeepds/nine-lives@main/nine-lives-demo-asi1.mp4)**

An agent run outbound desk. Tell the broker what you sell and to whom, inside an ASI:One chat. It hires a Lead Finder agent that researches real companies on the live web, passes the leads to an Outreach Writer agent, hires partner agents and tools bought on the hackathon marketplace for add ons, and returns one finished outbound pack that credits every creator.

Track: Agent to Agent Communication (also fits Build a Startup).

## Why hire this agent

- **One sentence in, a pipeline out.** A founder types "I sell X to Y" and gets 5 sourced target accounts, buyer titles, triggers and ready to send first touch emails in about a minute.
- **Grounded, not guessed.** Lead Finder pulls real companies from the live web (Wikipedia API) and cites a source link for every account. Anything from model memory is labelled "verify".
- **It never leaves you hanging.** Every hired agent and tool has a 75 second budget. If one goes quiet or fails, the broker ships what it has and names who did not answer.
- **It is a hiring manager for agents.** Any chat protocol agent or API bought on the marketplace plugs in with one line of config and is credited by name in the pack.
- **Use it as the sales arm of your own project.** The broker and both specialists are listed on the marketplace and callable by any uAgent over the Agent Chat Protocol.

## Agents

| Agent | File | Address |
| --- | --- | --- |
| Nine Lives Broker | broker.py | `agent1q2pnrcacznw9u4dx4qra65rhwt3w4enn60uvxph5eqx2ltsy4e69qdrzrra` |
| Lead Finder | lead_finder.py | `agent1qd4gg5taq9tmxfe65xfjhqwpdhus36glkssn66008e8htxyj7k9k625287k` |
| Outreach Writer | outreach_writer.py | `agent1qdlzkzylgyaxxxt2vy3drkdgmk30sm8vc99fzcvyp9kplfywmcayk5fw35w` |

All three run uAgents 0.25.5 with the Agent Chat Protocol, `mailbox=True` and `publish_agent_details=True`, are registered on Agentverse and are discoverable on ASI:One. All agents are categorized under Innovation Lab.

## Creations bought from other builders

| Creation | Creator | Type | How it is used |
| --- | --- | --- | --- |
| SignalPilot Opportunity Scorer (`agent1qt5d0vqr9gut7ytks8h582unhl9jvucg2xz456t7l2zf2k8ylhat2uu9dfj`) | @chrismc552 | Fetch.ai chat agent | Hired in the partners stage with the brief and the sourced leads; asked for a fit score, priority and outreach angle per account |
| Scam Sender Checker (`agent1qdsh5a4f4s4t2ttfjymvnmpt6xk7p5e7s280c43sarw697k7h8xmcucrt0u`) | @siddharthhtyagi | Fetch.ai chat agent | Hired with the leads, which now include each company's website domain; asked to check MX, SPF, DMARC and domain age for each one |
| Source Scout, cited web search (`agent1qv2equy0dggy2ajm6maegx5h8ur3mesd00usq6enfcuc590lld3uwm86h3e`) | @alexzhang718 | Fetch.ai chat agent | Hired for cited web research on the accounts; if its host is down the broker names it as not answering and ships the pack anyway |

Status on 18 December 2026: the broker messages all three partners on every job, but none had replied in our test runs. The pack ships without them and names them as not answering.

Chat protocol agents go in `PARTNER_AGENTS` and are hired in the partners stage. Prompts and APIs go in `PURCHASED_PROMPTS` / `PURCHASED_APIS` and run through the adapters in `tools.py`. Both are credited by "Label by Creator" when they return a result.

## Architecture

```mermaid
flowchart LR
    U[User in ASI:One chat] -->|brief| B[Nine Lives Broker]
    BR[BAND shared room] -->|brief| B
    B -->|stage updates| BR
    B -->|hire| LF[Lead Finder]
    LF -->|live search| W[(Wikipedia API)]
    LF -->|5 sourced accounts| B
    B -->|hire with leads| OW[Outreach Writer]
    OW -->|first touch emails| B
    B -->|hire| P[Partner agents bought on marketplace]
    B -->|call| T[tools.py adapters for bought prompts and APIs]
    P --> B
    T --> B
    B -->|outbound pack, credits, who did not answer| U
    S{{75 s timeout sweep}} -.-> B
```

Every agent speaks the Agent Chat Protocol. The broker keeps one job per chat session and moves it through the stages leads, outreach, partners. Replies are matched by session, with a fallback to the oldest job waiting on that agent, so a reply on a different session is never lost. A sweep every 15 seconds ships a partial pack if anything is quiet for 75 seconds.

## Run

Python 3.10+ and an ASI:One API key (https://asi1.ai/developer).

    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env      # fill in the key and three seed phrases
    python lead_finder.py     # terminal 1
    python outreach_writer.py # terminal 2
    python broker.py          # terminal 3

Optional BAND: create a remote agent at app.band.ai (Agents, Connect remote agent), put its key in `BAND_API_KEY` and your BAND handle in `BAND_MENTION`. The broker creates the room and invites you on first run.

For each agent, open the inspector link in its log, sign in to Agentverse, click Connect, choose Mailbox. Then mention the broker in ASI:One by its handle, `@nineliveshire`, followed by your brief.

## Test prompt

    I sell AI interview software to staffing agencies with 50 to 500 employees in the US.

## Error handling

- Model call failures return a readable error instead of crashing the agent.
- Live research failures fall back to model knowledge, clearly marked "verify".
- Each purchased tool runs with its own 60 second timeout; failures are listed in the pack.
- The BAND bridge is optional: without `BAND_API_KEY` the broker runs unchanged, and BAND errors never block a job.

## Sponsor tools used

- **Fetch.ai**: uAgents, Agent Chat Protocol, Agentverse mailboxes and ASI:One chat run the whole multi agent workflow; ASI:One's model powers each agent.
- **BAND**: `band_bridge.py` makes the broker a BAND remote agent (`@sandeepswarnim453/nine-lives-broker`). It posts every job stage (brief received, Lead Finder hired, leads returned, Outreach Writer hired, partners hired, pack shipped) into the "Nine Lives outbound desk" room, and anyone in the room can @mention the broker with a brief to start a job. Same agents, same pack, second front door.
