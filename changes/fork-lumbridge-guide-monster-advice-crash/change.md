---
track: fork
priority: P2
---
# The Lumbridge Guide's "What monsters should I fight?" answer no longer disconnects the player

Seen by client-android-243-mobile-gameframe-live (run 778) on the live server (aba1e1314), 2026-12-25 23:06:40Z: choosing option 2, "What monsters should I fight?", of the Lumbridge Guide (npc.lumbridge_guide, 3238,3220) and continuing past the player's line force-disconnects the player (combat level under SELF_SUFFICIENT_COMBAT). Server log: Error processing input cycle for player, ArrayIndexOutOfBoundsException: Index 8 out of bounds for length 8 at TextAlignment.splitText(TextAlignment.kt:127), generatePageList, generateChatPageList, ProtectedAccess.chatNpc, LumbridgeGuide.monsterAdvice(LumbridgeGuide.kt:92); then Logout cause=forced disconnect. Cause: that chatNpc is one string of seven sentences, over the 8 lines (MAX_TOTAL_LINE_COUNT, two pages) generatePageList holds. The server throws, so any client is hit, desktop included. Repro: on any login ::tele 3237 3222, Talk-to Lumbridge Guide, continue, option 2, continue. Fix: the pages the official dialogue shows (recordings, then the wiki transcript); check every other chatNpc, chatPlayer and mesbox text of the content for one over 8 lines, the same crash. Done when a low-level account walks the guide's whole monster branch and stays logged in, and no text of the content exceeds what its page list holds.

## The Lumbridge Guide has the current official dialogue
The user's word (question 63): replace it with the current official dialogue. The official game replaced the Lumbridge Guide's whole dialogue on 3 November 2026 (wiki Changes); 'What monsters should I fight?' is no longer in it. This change replaces the server's older, partial dialogue with the current one, every branch, option and page break, from recordings and the wiki transcript of the version since 3 November 2026.
This supersedes, in the section above, the pages of the older monster branch and the walk through it. The check of every other chatNpc, chatPlayer and mesbox text for one over what its page list holds stays.
Done when every branch of the guide's dialogue matches the current official one, for each player state it distinguishes, the older dialogue is gone, and a low-level account walks every branch and stays logged in.

## Answered under v9
- The official game replaced the Lumbridge Guide's whole dialogue on 3 November 2026 (wiki Changes); 'What monsters should I fight?' is no longer in it. The server has the older dialogue, partly (no answer for a player without a weapon, simpler follow-up menus). This change fixes the disconnect in that older dialogue. Is that enough here?
  → b: replace it with the current official dialogue
- In the current dialogue the Lumbridge Guide also pays owed XP to players who finished certain quests before 3 November 2026, when XP was added to them. On our server those quests pay their XP on completion. Only Rune Mysteries was once without it (its 500 Runecraft XP came on 14 December 2026), and no saved data shows who finished it unpaid. Should the guide have this branch?
  → a: A
