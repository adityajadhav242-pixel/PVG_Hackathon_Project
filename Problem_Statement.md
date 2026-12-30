# Suspicious-Message Awareness Tool

## Guiding Question

Which scholarship forwards still need a correction?

## Background

A scholarship announcement reaches several class groups. One forward changes the fee,
another changes the deadline, and a class representative corrects just one detail. A later
office notice also changes the deadline. Sending the same correction to every group
would create fresh confusion.

## Problem Description

Use the fictional forwarding records supplied during the event:

- The original message contains both fields.
- Each forward identifies its parent and records only the fields it edits.
- An omitted field keeps its parent’s value.
- An explicit deletion leaves that field unknown.

Compare each field with the office record for that scholarship. Trace discrepancies to the
last message that changed the field. A forward that restores the correct value ends the
issue for its branch until another edit occurs. Isolate broken or circular chains for review.

## Exact Problem Statement

Build an offline tool that groups affected message IDs by disputed field and originating
edit. Generate the smallest set of correction notes, one for each group. Keep unknown
details separate from incorrect ones. Save the decisions and show which notes can be
withdrawn after an office update. Write all application code yourselves during the
Codeathon using the data issued at the start.
