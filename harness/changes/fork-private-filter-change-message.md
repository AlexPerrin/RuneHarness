---
slug: fork-private-filter-change-message
track: fork
priority: P3
---
# Changing the Private chat filter sends no 'Changes will take effect on your friends channel' message

Found by qa run 407 judging fork-private-filter-reverts-at-login (head 7f472c1). RSProx: after set_chatfiltersettings that changes the private value, the official server sends message_game type=friendnotification "Changes will take effect on your friends channel in the next 60 seconds." (1757.txt l.277842-277844, 3836.txt after l.62095, 66408, 68864, 70880; not after l.90608-ish repeats, so the trigger condition needs the recordings: 1098, 1718, 3270, 73, 75 also hold it; 3276 sends it after friendchat_setrank). The fork's SetChatFilterSettingsHandler sends no message. Done when a Private filter change sends the message under the conditions the recordings show, in game.
