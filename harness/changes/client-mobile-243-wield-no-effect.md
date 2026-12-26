---
slug: client-mobile-243-wield-no-effect
track: client
priority: P2
---
# Wield on an inventory item does nothing on the 243.3 mobile client

Seen in run 759 (client-android-243-extinfo-blocks-live) on the live server, official 243.3 client, account h2ecc2f3e9m rank 0: Wield never took effect on items 1277, 1171, 841, 882. devtools item_action logged 'menuAction CC_OP id 3: timed out' three times; a devtools click, an adb tap and a 300 ms hold left the inventory unchanged. get_menu names Wield identifier 1 when idle and 3 while the item is held. Server HeldOpScript throws on Op1 and logs no exception. Cause not established: client, devtools or server. Done when Wield equips the item on the mobile by a tap and by item_action, or the server defect is filed on the fork track.

## alert 136 fault 759 (×1, first 2026-12-25T22:09:12+00:00)
client 243.3 mobile on live (account h2ecc2f3e9m, rank 0): Wield never took effect on 4 inventory items (1277, 1171, 841, 882), cause not established. devtools item_action logged 'menuAction CC_OP id 3: timed out' three times (it waits for a long-press menu that did not open); a tap by devtools click, by adb tap and by a 300 ms hold left the inventory unchanged. get_menu names Wield identifier 1 when idle and 3 while the item is held. Server HeldOpScript throws on Op1 and its log holds no exception. Also, list_interfaces names only 601 at 4f19cfd (c52da37 on client-android-243-mobile-gameframe-live addresses that).
