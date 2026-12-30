# Self-hosting part 5: accounts an operator runs

**Approved by the operator, 2026-12-30.** Part 5 of #624 (#629). Checked against the code by a fresh reviewer, and
revised. Closes gaps 9, 26, 29, 32, 37, 40, 54, 55 and 71 of [the
research](../../../notes/research/2026-12-30-self-hosting.md); 68 was closed by #622.

## Why

An institution's site has invited adults and often no mail. Today nobody can join it or reset a password without mail;
an invite no longer makes an account, so it needs open sign-up; operators cannot see a learner's account, and so cannot
stop one; an address stays held by whoever left; and nobody can say who changed a role.

## What it does

An operator **adds a person**. The account exists at once, and the only link is *set your password*. The same link is
how a forgotten password is reset, with mail or without. Invites, with their table, mail and join page, are deleted.

## Decisions

### Joining and passwords

**A1. Adding a person makes the account.** An operator gives an address, a name if they like, and *Learner* or a role.
The address counts as verified, on the operator's word: without mail nobody could prove it. The page says to add only
people who are 13 or older.
- An address with an account is refused, saying whether that account is active or deactivated, since the answer differs:
  change its role, or reactivate or remove it.
- An unverified sign-up that only claimed the address gives way, as it does to GitHub's verified one (M8.1 D1).

**A2. The link is allauth's own password reset link**, made for an account by an operator. It works once and for three
days. It is shown to the operator, once, to pass on; where the site sends mail, it is mailed too, in words for someone
who was added, after the account is saved, and with a time limit: a mail that fails or hangs leaves the shown link as it
is. The form shows the address and the role back before it adds, since a mistyped address would be mailed a way in.
- **It dies** when it is used, when an operator makes a newer one, when the person signs in, and when the account *or
  the operator who made it* changes role, is deactivated or is removed. This uses allauth's setting for its token
  (`PASSWORD_RESET_TOKEN_GENERATOR`): ours adds one number to what allauth signs, `link_count`, kept on the account the
  link is for and raised at each of those but the first and third, which allauth signs itself. When an operator stops
  being one, the same step raises it on every account they made a link for in the last three days. A count and not the
  state, or reactivating would bring an old link back.
- **A reset asked for by mail raises nothing**: anyone can ask for any address, and could keep killing an operator's
  link.
- **Setting a password writes the password and nothing else**, and only if the account is still active with the password
  and count the link was checked against; else the link is refused. allauth saves the whole row it read earlier, which
  today can undo a deactivation. The same holds for changing one's own password.
- **The secret is after the `#`**, at `/set-password#…`, which no browser sends and no log holds. The page takes it out
  of the address bar once read. Mailed resets use the same page and link. nginx's rule for hiding tokens keeps
  `verify-email` and loses the rest.
- The page first asks whether the link still works and says whose account it is, so a dead one is known before typing.

**A3. Without mail, *Forgot your password?* says to ask whoever runs the site**, and offers no form. Off this computer
such a site sends mail nowhere: today it prints links to the log. On this computer the console counts as mail.

**A4. One setting says who may sign up**: `CODE_SIGN_UP=open` or `closed`, for email and GitHub alike. A GitHub account
already linked still signs in; **linking one is refused** until it is designed, for it would outlive every new password.
Unset it is *open*, as now; part 7's installer writes *closed*. *Open* on a real address without mail is refused at
start, since nobody could finish signing up by email.

**A5. What a page must know about its site is one object**: `/api/me` sends `site: {authoring, sign_up, mail}` in place
of part 4's lone `authoring`. Closed, nothing links to sign-up, and its address says the site adds people itself.

**A6. The first operator is Django's `createsuperuser`, and `changepassword` rescues one.** `invite_operator` goes.
Neither can give a role to an account that exists; the People page does that. `changepassword` leaves no line in A9.

### Running the accounts

**A7. *Team* becomes *People*** (`/studio/people`), for operators only, and lists every account: name, address, role and
state. Never evidence, nor when someone last signed in (the operator's decision). Choosing a role asks before it saves *(added by the final review)*. It opens on those with a role;
*Learners* is the other tab. A removed account is not listed, and no action finds it. *Author* is offered only where
lessons are written, as now. Search by name or address, 50 at a time, in the database.

```
People                                                     [ Add a person ]
[ Team 4 | Learners 212 ]                     Find by name or address
Name         Address             Role                     State
Ada Lopes    ada@example.org     Author|Reviewer|Operator  Active            ⋯
Bo Reis      bo@example.org      Author|Reviewer|Operator  Password not set  ⋯
                                                        ⋯ New password link
                                                          History
                                                          Deactivate
                                                          Remove…
```

States: *Active*; *Password not set* (nor any linked sign-in); *Address not verified*, which can only be removed or
added over; *Deactivated*. A learner gets a role, and a member becomes a learner again, here.

**A8. Deactivate and Remove are two things.** *Deactivate* stops sign-in at once and ends every session for good, so
reactivating brings no old browser back; the address stays held. *Remove* is what a person's own *Delete my account*
does already: the evidence goes, Studio's history keeps a *Former member*, and the address is free. So a new holder of
an address is added anew and gets nothing of the old account. *Remove* asks first, and names what is lost. Neither works
on the last active operator, nor on yourself. An answer still on its way when an account is removed is refused.
- **Every action checks its operator again** once it holds the team's lock, so one who has just lost the role finishes
  nothing.
- *What this cannot do:* while a leaver's account is active, whoever gets their address by mail can reset its password.
  The page for adding someone, and the guide of part 7, say to remove people who leave.

**A9. Every change of access is kept**: added, role from and to, deactivated, reactivated, password link made, removed;
when, to whom and by whom. One append-only table, one writer, which also raises A2's count. The guard that holds each
state to one writer learns `role` and `is_active`, within `accounts` only. *History* shows one account's, and *All
changes* the site's, removed accounts included. A person sees the last password link made for them, with who made it and
when, on their own Account page, and all of theirs in their export. A removed person's rows name only *Former member*;
an account that never proved its address takes its rows with it.

### What goes

`Invite`, its routes, mail, page and command, and CA0103–CA0106 and CA0110–CA0112, retired; CA0101 and CA0107–CA0109 are
reworded. Invites still waiting stop working: no site is live. Reset links already mailed stop working too.

## What it touches

| Where | What |
|---|---|
| `accounts/` | `people.py` (add, link, change, remove: the one writer), the token, the event; `invites.py` and its command deleted; a migration |
| `config/` | `CODE_SIGN_UP`; mail that goes nowhere, and its time limit; the link's address |
| `learning/` | storing answers locks the account and refuses one that is gone |
| `apps/web` | *People* in place of *Team*; `/set-password` in place of `/reset-password/<key>` and `/join`; sign-up, sign-in and Account; the boards first |
| `ops/` | nginx's rule, `stack-check.sh`'s token paths, and `ops/address`, which has no mail and so runs *closed* |
| `tests/guards` | a state's writer is matched within its own app |

## How it is proved

- With no SMTP: `createsuperuser`, add a person, set the password in a browser, sign in; forget it, and the same again.
- The link: used twice, twice at once, after three days, after a newer one, and after each change to either account,
  reactivation included.
- A password being set while the account is deactivated, demoted or removed, on two connections: the operator's act
  stands.
- A browser signed in before *Deactivate* stays signed out after *Reactivate*.
- Closed: email and GitHub sign-up both refused at the API, and a linked GitHub account signs in.
- A person removed and their address added again: no evidence, role, name or session of the first.
- Two operators at once: adding one address; removing each other; demoting each other.
- Each way to change role or access leaves one event with its author, `createsuperuser` and *Delete my account*
  included.
- No link's secret in nginx's log, the API's log or a Referer, on the running stack.
- *People* with 5,000 accounts costs the same few queries as with five.
- An allauth upgrade that stops using our token fails a test.

**Tried already**, on allauth 65.19.7 in a throwaway database: its reset link sets the first password of an account that
never had one, works once, answers whose account it is, and takes an address with `#`. It also let a *deactivated*
account set a password, which A2 stops. A reset under way undid a deactivation 50 to 200 ms later; that, and four more
defects of today's code, are issues of their own, fixed first.

## Rejected

- **Keeping invites, and making them create accounts.** Two links that each let a person in, with two sets of rules.
- **A temporary password the operator types.** It is known to two people, and rarely changed.
- **Our own link and table.** allauth already makes, limits and expires one; ours would be a second to keep safe.
- **The link only by mail when there is mail.** Two ways to add someone, and the shown one still needed when mail fails.
- **Freeing the address on *Deactivate*.** Then reactivating could find the address taken.
- **Signing the person in once the password is set.** One step less, but whoever opens the link first would be inside.
- **Working out *closed* from whether there is mail.** A site with mail may still want only the people it adds.
- **Showing when someone last signed in.** It says who studies and who does not.

## Risks

- **An operator can enter anyone's account** by making a link and using it. Accepted: they run the server. The person
  sees that a link was made and by whom, and their old password stops working.
- **The link holds the account's number in the database**, as allauth's mailed one does today. It says roughly how many
  accounts there are, to the person it is for.
- **A wrong address, where the site sends mail, lets a stranger in** with whatever role was given. The form asks to
  check it; removing the account ends it.
- **Many people behind one address** share allauth's limits: 20 passwords set a minute. Part 7's guide says so, for a
  class.

## Not in this part

Changing one's address, linking GitHub to an account that has a password, importing a list of people, institution
sign-in, pupils under 13, two-factor sign-in.

## What this changes in older decisions

M8.1: sign-up is a setting (D1), invites go (D3), and Studio lists learners' accounts (D4), whose export now names the
operator who changed them. M4.3's *seven days, single use* invite goes. Invariant 9 stands: nobody sees an individual's
learning.
