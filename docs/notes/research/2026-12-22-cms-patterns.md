# How content platforms check, preview, run jobs and split their admin

Read on 2026-12-22 for the refactor's part 8, at the operator's request, and checked against the parts that are
done and the ones to come. Wagtail's preview was read in its source (`main` branch); the rest from each project's
documentation, so it is practice and not proof.

## Checking and previewing what an author types

| Platform | What it does | Source |
|---|---|---|
| Wagtail | The editor posts the whole edit form to a preview view, debounced (`WAGTAIL_AUTO_UPDATE_PREVIEW_INTERVAL`, 500 ms by default), only while the preview or checks panel is open. `PreviewOnEdit.post()` runs the save's form validation with required fields deferred, commits nothing, keeps the valid form in a `FormState` row and answers `{is_valid, is_available}`; while the form is invalid the panel keeps the last valid preview. | [preview.py](https://raw.githubusercontent.com/wagtail/wagtail/main/wagtail/admin/views/generic/preview.py), [PreviewController.ts](https://raw.githubusercontent.com/wagtail/wagtail/main/client/src/controllers/PreviewController.ts), [4.0 notes](https://docs.wagtail.org/en/v4.1/_sources/releases/4.0.md.txt) |
| Wagtail | A StreamField block is a class whose `clean()` is its validation, for a save and a preview alike; drafts defer `required` (`required_on_save` opts back in). | [StreamField validation](https://docs.wagtail.org/en/latest/advanced_topics/streamfield_validation.html) |
| Payload | The server validates and renders form state (`form-state`), re-rendering only the fields that changed; client-side live preview only merges form state for drawing. | [commit e87521a](https://github.com/payloadcms/payload/commit/e87521a), [live preview](https://payloadcms.com/docs/v3/live-preview/client.md) |

## Background jobs

| Platform | What it does | Source |
|---|---|---|
| Django 6.0 | `TaskResultStatus` has four states: READY, RUNNING, FAILED, SUCCESSFUL; a result is a snapshot, refreshed by `refresh()`. There is no cancelled state and no way to say a worker stopped reporting. | [Tasks](https://docs.djangoproject.com/en/6.0/topics/tasks), [forum](https://forum.djangoproject.com/t/pluggable-taskresultstatus/45300) |
| Payload | A job is a row in `payload-jobs` with its status, retries and error; a workflow chains tasks and resumes from the step that failed; tasks are not retried unless asked. | [jobs queue](https://payloadcms.com/docs/jobs-queue/overview), [tasks](https://payloadcms.com/docs/jobs-queue/tasks), [workflows](https://payloadcms.com/docs/jobs-queue/workflows) |

## Splitting an admin into apps

| Platform | What it does | Source |
|---|---|---|
| Wagtail | Each app has a `wagtail_hooks.py`; `@hooks.register("register_admin_menu_item")`, `register_admin_urls` and viewsets add its menu and pages, so the shell lists nothing itself. | [hooks](https://docs.wagtail.org/en/latest/reference/hooks.html) |
| Payload | One field component per field type, swapped by config, with slots for the field, its label, its cell and its filter. | [customizing fields](https://payloadcms.com/docs/admin/fields) |

## What it means here

| Part | Takes |
|---|---|
| 5, 6 (done) | Confirmed: blocks are classes, a node one JSON document, as StreamField. Code avoids StreamField's migrations: the index is rebuilt from files. |
| 7 (done) | Confirmed: a revision is the whole node; warnings and the checklist are Code's deferred `required`. |
| 8 | The save's validation is the check (a dry run), 500 ms after typing stops, the last good drawing kept while refused. No stored preview state. |
| 9 | One `Job` with Django's four states plus an explicit *stuck* (past its deadline, today's `expire()`), retries and the error on the row, as Payload's. Celery stays (R1). |
| 10 | Each Studio app registers its router and its rail entry; the shell lists none, as Wagtail's hooks. |
| 11 | One control per kind of field, with set slots, as Payload's field components; the per-kind record of parts 5 and 8 applied to controls. |
