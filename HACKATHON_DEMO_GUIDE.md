# ForwardTrace Hackathon Judge Demo Guide

This is a button-by-button walkthrough for the seeded demo. It covers the admin and student experiences, the live message simulator, the report-to-correction loop, and the optional online AI features.

## 1. Prepare before the judge arrives

### Start the app

Use the Windows commands from [README.md](./README.md) to start the backend and frontend in separate terminals. Confirm both are running before signing in.

The demo needs the seeded college data: Scholarship S1, groups G01-G05, students S001-S005, and sample forwards M1-M8. If the college is not seeded, run the seed command from the README. Do not reset a database containing real or needed data.

### Have both accounts ready

- **Admin:** use the admin username and password configured privately for this demo.
- **Student:** use `${COLLEGE_CODE}-S001` (default `PVG-S001`) and the configured student PIN.
- Never display or paste passwords, PINs, API keys, or `.env` contents to the judge.
- If `COLLEGE_CODE` is not `PVG`, replace the `PVG-` prefix in the group and student examples below.

### Use a disposable demo database

Publishing notices, adding forwards, changing memberships, approving notes, and reviewing reports persist. Use a disposable seeded database for the presentation. The **Reset demo** button only removes simulator-generated forwards; it does not undo those other actions. The seed `--reset` command replaces the configured college's data, so only use it on a backed-up demo database before the presentation.

### Know what is online-only

The checker, tree, and fixed chatbot work offline. Voice extraction, pasted-text extraction, and remote document checking require an available Gemini configuration and the admin **AI offline** switch to be off. If they are unavailable, show the on-screen reason and continue with the offline flows. Use only synthetic sample text if enabling remote document checking.

## 2. Suggested opening

> “ForwardTrace compares scholarship forwards with the office record. It shows where a changed fee or date entered the message tree, lets students report a problem, and lets the office issue and approve a correction. The tree can also update live as simulated forwards arrive.”

Start with the pre-seeded Scholarship S1 record: fee ₹500, deadline 10 January 2027, target group Class A. In the seeded tree, M3 changes the fee to ₹750, M4 changes the deadline to 15 January 2027, M6 removes the deadline, and M8 is a missing-parent review item.

## 3. Admin walkthrough

### 3.1 Sign in and orient the judge

1. On the login screen, click **Admin**.
2. Enter the configured admin username and password.
3. Click **Sign in as admin**.
4. The app opens the **Tree** tab.
5. Point out the top navigation: **Tree**, **Notices**, **Forwards**, **People**, **Notes**, **Reports**, and **Documents**. The **AI offline** switch is in the top bar.

### 3.2 Read the scholarship tree

Stay on **Tree**:

1. In **Select scholarship**, choose **S1 · Scholarship S1**.
2. Start on **All messages** and point out the official message, its group copies, and the forward branches.
3. Point out the counters for **Incorrect messages**, **Unknown details**, and **In review**.
4. Click **Incorrect** to focus the fee/date mismatches; click **Unknown** for missing values.
5. Click **Review** to show the orphan message M8 and the **Review items** tray.
6. Click **All messages** to restore the full tree.
7. Use the React Flow zoom controls if the tree is too small; drag the canvas to pan.

**After this:** stay on **Tree** for the streaming demonstration.

### 3.3 Live streaming messages, end to end

The simulator publishes `tree_changed` events over the admin-only event stream. The Tree page listens for those events and refreshes the tree and notes without a manual page refresh.

1. Confirm **S1 · Scholarship S1** is selected and **All messages** is active.
2. Click **Start**.
3. Wait one simulator interval for each message. The default interval is 5 seconds; use the configured interval if it has been changed.
4. Watch the new nodes appear in the tree. The seeded simulator sends these four forwards in order:

   | Tick | Source | Destination | What to point out |
   |---|---|---|---|
   | 1 | M5 | G03 / S003 | A forward with no field edit |
   | 2 | M3 | G05 / S005 | Fee changes to ₹1,000 |
   | 3 | M2 | G04 / S004 | A forward with no field edit |
   | 4 | M6 | G04 / S004 | Deadline changes to 20 January 2027 |

5. Point out that the tree changes without refreshing the browser. The **Notes** list is also invalidated as new messages arrive.
6. Click **Pause** after the fourth tick (or after enough updates for the judge). The simulator repeats its four-row sequence until paused.
7. Click **Reset demo**. This pauses the simulator and removes only messages whose source is the simulator.
8. Stay on **Tree** and confirm the simulator-generated branches disappear and the seeded tree remains.

If the page reports that live updates disconnected, reload the page while signed in as admin and return to **Tree** before starting again.

### 3.4 Publish and update an office notice

Use a disposable demo database; these records persist.

1. Click **Notices**.
2. Under **Publish notice**, enter:
   - Scholarship name: `Judge Demo Scholarship`
   - Fee: `1200`
   - Deadline: `2027-03-15`
   - Target groups: select **PVG-G01 · Class A** (or the matching configured college code).
3. Check the **Official notice preview**.
4. Click **Publish notice**.
5. Confirm the new scholarship appears in the **Published scholarships** table on the same tab.
6. In the left navigation, click **Tree**. In **Select scholarship**, choose the newly published scholarship (normally S2 in a fresh seed).
7. Point out the official notice and its copy in the tree.
8. Click **Notices** again. Under **Update office record**, select the new scholarship, enter new fee `1300` and deadline `2027-03-20`, then click **Update notice**.
9. After the success toast, go to **Tree**, keep the new scholarship selected, and show the new office-record version/branch.
10. Go to **Notes** to show the correction notes produced for earlier copies that no longer match the latest record.

**Where changes appear:** first in the **Published scholarships** table; then in **Tree** and **Notes**.

### 3.5 Add manual and CSV forwards

#### Manual forward

1. Click **Forwards** and make sure the **Manual** tab is selected.
2. Fill in:
   - **Source message ID:** `M2`
   - **Target group:** `PVG-G02 · Class B`
   - **Student sender:** `PVG-S001`
   - **Fee:** choose **Change value**, enter `650`
   - **Deadline:** leave **Keep source value**
   - **Optional message text:** `Judge demo manual forward`
3. Click **Add forward**.
4. Go to **Tree**, select S1, and click **Incorrect** to show the newly added mismatch.
5. Go to **Notes** to show the generated fee correction.

The **Delete (unknown)** choice is also available for fee or deadline. Use it when demonstrating how missing information is represented; choose **Keep source value** to inherit a field.

#### CSV preview and import

1. Return to **Forwards** and click the **CSV** tab.
2. Prepare a UTF-8 CSV with these exact headers and rows:

   ```csv
   message_id,parent_id,group_id,student_id,fee,deadline,text
   J100,M2,PVG-G02,PVG-S001,700,,Valid demo CSV forward
   J101,M2,PVG-G02,PVG-S999,900,,Unknown student test row
   ```

3. Under **CSV file**, choose the CSV.
4. Click **Preview CSV**. Show that J100 is **Ready** and J101 has an **Unknown student** validation error.
5. Click **Import rows**. The valid row imports; the invalid row is rejected and reported.
6. Go to **Tree**, select S1, and show J100. Go to **Notes** to show the corresponding correction.

Blank CSV fields inherit values. Use `DELETE` in `fee` or `deadline` to mark that field unknown.

### 3.6 People and group membership

1. Click **People**.
2. Show the **Student accounts** table and the **Groups and membership** cards.
3. To demonstrate membership changes, select `PVG-S002` in the **PVG-G01 · Class A** card and click **Add member**. This student is not in G01 in the seed.
4. Show the student in the updated member list.
5. Click **Remove** next to that student to restore the seeded membership.
6. Optionally enter `Judge Demo Student` under **Add student**, then click **Add student**. A one-time PIN appears; do not project or share it. The account persists and there is no delete button.
7. Optionally add a group under **Add group**; the new group appears in **Groups and membership**.

**After each membership action:** stay on **People** and point out the refreshed group card.

### 3.7 Review notes

1. Click **Notes**.
2. Find a fee or deadline correction note, such as the note whose origin is M3.
3. Point out the affected message IDs, state, and change.
4. Click **Approve** to set the source message's noted field to the latest office-record value. The app recalculates descendants and refreshes the tree, checker, and student messages. The approved note remains visible as correction history.
5. Click **Reject** on a different draft note to demonstrate that rejection changes only the decision; the message and tree values stay as they were.
6. The note state and decision history update on the **Notes** tab.

To show the approved note from the student side, use **My messages** after signing in as a student (Section 4).

### 3.8 Documents and the offline switch

#### Upload a synthetic document

1. Click **Documents**.
2. Select **S1 · Scholarship S1**.
3. Choose a small UTF-8 `.txt` file (PDF, PNG, and JPG are also accepted). A synthetic example:

   ```text
   Scholarship code: S1
   Fee: 500
   Deadline: 2027-01-10
   ```

4. Click **Save document**.
5. Show the saved entry in the **Stored documents** table.
6. If online AI is unavailable, the page says it was saved locally and the optional check was skipped. If online document checking is enabled, use only synthetic content because the file is sent to the configured AI file service.

The hardcoded chatbot does not read uploaded documents. Students cannot download them.

#### Generate and import a multi-forward CSV

1. Stay on **Documents** and scroll to **Generate a sample forwards CSV**.
2. Select the scholarship whose tree should receive the sample forwards.
3. Click **Download sample CSV**. The generated file contains two forwards, uses the selected scholarship's official root as `parent_id`, and chooses an existing group and member. Blank message IDs are assigned during import.
4. In **Import scholarship forwards from CSV**, click **CSV file** and select the downloaded sample.
5. Click **Preview CSV**, confirm both rows are **Ready**, then click **Import rows**.
6. Go to **Tree**, select the scholarship chosen in step 2, and show both newly added branches. Go to **Notes** to show notes for the deliberately changed fee and deadline.

The downloaded rows intentionally vary the fee and deadline so the tree demonstrates incorrect values. Imported rows require a valid existing group and a student who belongs to it; the generated sample selects both for you.

#### Demonstrate offline mode

1. In the top bar, check **AI offline**.
2. Go to **Check a message** as a student later to show the explanation and disabled voice/text extraction.
3. Point out that the manual checker and fixed chatbot still work offline.
4. If you need the online voice/text/document flows, uncheck **AI offline** as admin and use a privately configured API key. Do not show the key.

## 4. Student walkthrough

### 4.1 Sign in as a student

1. Click the top-right **Sign out** button.
2. On the login screen, click **Student**.
3. Enter `${COLLEGE_CODE}-S001` (default `PVG-S001`) and the configured student PIN.
4. Click **Sign in as student**. The app opens **Check a message**.
5. Point out that the student sees **Check a message** and **My messages**, but no admin tabs or **AI offline** switch.

### 4.2 Check a seeded message and report it

1. On **Check a message**, set:
   - **Scholarship:** S1
   - **Fee:** `750`
   - **Deadline:** `2027-01-10`
   - **Message ID:** `M3`
2. Click **Check message**.
3. Show that the details match message M3, but the ₹750 fee is **incorrect** compared with the official ₹500. The deadline is correct.
4. Click **Report a wrong message**.
5. Point out the success toast.

**After the report:** the student can click **My messages** to see messages in their own groups. The report itself is reviewed by the admin next.

### 4.3 Show the student's group messages

1. Click **My messages**.
2. Show that the list is limited to the student's groups and that each card shows fee/deadline status.
3. If an admin approved a note in Section 3.7, show its text under **Approved correction notes** on an affected message.

### 4.4 Ask the fixed chatbot questions

1. Click the floating **Assistant** button.
2. Click one of the displayed question buttons (or copy the exact prompt below into **Your question**).
3. Click **Send** and show the hardcoded response and **Hardcoded demo response** label.

Student prompts:

- “What is the official fee and deadline for Scholarship S1?”
- “Is message M3's fee correct?”
- “What should I do if a forwarded message looks wrong?”

The admin has a different set of three prompts. The chatbot works offline, but it does not answer arbitrary questions or read live records.

### 4.5 Optional voice and pasted-text extraction

Only demonstrate these if online AI is configured and **AI offline** is unchecked.

1. Stay on **Check a message**.
2. In **Paste message text**, paste synthetic scholarship text.
3. Click **Extract pasted text**. Review extracted values and the comparison with the office record.
4. Click **Use these details in the checker**; verify the scholarship and fields, then click **Check message**.
5. For voice, click **Record voice**, allow microphone access, speak the synthetic message, and click **Stop recording**. Recording also stops automatically after 30 seconds.
6. Review the extraction result, then use **Use these details in the checker** and **Check message** as above.

If the app shows an AI-unavailable reason, skip this optional flow; do not delay the offline demonstration.

## 5. Close the student-report-to-admin-correction loop

After the student submits the report in Section 4.2:

1. Click **Sign out**.
2. Sign in as **Admin**.
3. Click **Reports**. Find the open report for M3 and its fee field.
4. Click **Accept & add correction**. The app navigates to **Forwards** with source message M3 prefilled.
5. On the **Manual** form, choose target group **PVG-G03 · Class C** and sender **PVG-S002**. The student belongs to both the source and target groups.
6. Set **Fee** to **Change value** and enter `500`; leave **Deadline** as **Keep source value**.
7. Click **Add forward**.
8. Go to **Tree**, select S1, and show the corrected child branch.
9. Go to **Notes** and approve the fee correction note for M3.
10. Click **Sign out**, sign in as `PVG-S001`, then click **My messages**. Show the approved correction on the affected message.

This demonstrates the complete loop: student check → report → admin accepts → corrected forward → office approves note → student sees correction.

## 6. Where to go after each meaningful action

| Action just completed | Next tab or view |
|---|---|
| Sign in as admin | **Tree** |
| Change a tree status filter | Stay on **Tree**; return to **All messages** afterward |
| Start simulator | Stay on **Tree** and watch live arrivals |
| Pause or reset simulator | Stay on **Tree** and verify the nodes |
| Publish a notice | Stay on **Notices** for the table; then **Tree** for the branch |
| Update an office record | **Tree** for the new version; **Notes** for resulting corrections |
| Add a manual forward | **Tree** for the new node; **Notes** for the correction |
| Preview/import CSV | Stay on **Forwards** for validation/result; then **Tree** and **Notes** |
| Add/remove a group member | Stay on **People** and show the membership card |
| Approve/reject a note | Stay on **Notes**; then student **My messages** for approved notes |
| Upload a document | Stay on **Documents** and show the stored row/warning |
| Student checks a message | Stay on **Check a message** for statuses and origin |
| Student sends a report | Sign in as admin and open **Reports** |
| Admin accepts a report | Complete the correction in **Forwards**; verify in **Tree**, then **Notes** |
| Student asks assistant | Stay in the assistant drawer and show the fixed response |

## 7. Finish cleanly

1. If the simulator is running, return to **Tree** and click **Pause**.
2. If you want to remove simulator-generated rows, click **Reset demo** and verify the baseline tree.
3. Sign out using the top-right **Sign out** button.
4. Keep the demo database and any one-time PIN private. Before repeating the full presentation, restore a backed-up disposable seed database; **Reset demo** does not undo notices, reports, membership changes, or manual/CSV forwards.
