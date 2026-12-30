# Six fixes to what a person's data can reach

Found while reviewing self-hosting, all in today's code, and fixed at once on the operator's word. No issue
was opened: the repository is public, and `SECURITY.md` asks for such reports in private.

| Was | Now |
|---|---|
| A tab still showing one person sent their answers under whoever signed in from another tab | every send and fetch names its account; another's is refused (CA0117) and stays unsent |
| The API's access log held what a learner knows (`known=`), and invite tokens | nginx writes the only access log: no query, no referer, no token |
| nginx logged the path of a mailed reset link | its token is replaced by `-` |
| A deleted member's private assistant chats stayed, and their export left them out | in the export, and deleted with the account |
| An operator's invites still worked after they were deactivated or demoted | withdrawn when they stop operating, or delete their account |
| A deleted person's address stayed on their invites and in expired sessions | taken off the invites; expired sessions are deleted daily |

**What nginx no longer says:** its error log keeps only what stops it, since an error's line repeats the whole
request. A failed request still shows in the access log by its status.

**Left as they are:** with no SMTP host, mail and the links in it are printed to the API's log. That is for
development; self-hosting's part 5 ends it. A deleted account's live sessions elsewhere stay in the table,
unusable, until they expire: at most 14 days. Accounts deleted before this fix keep their address on old invites.
