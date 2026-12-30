<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: a borrowed index and a blocked version (#568), and a Book's bind_inactive (#572)

- **From:** commit 9da47874c (Melder 0.2.8382). Not built.
- **Built from:** part 2 of #568, approved by the owner on 2026-12-30; #572 as part 2 of #565 describes it. One landing
  with #565.

## Behavior (`src_components.md`: "ConduitWard Contract Graph", "Ownership Transfer", "Spellbook Core", the restore,
"Meld Resolution Runtime")
- The lender checks each version before it goes over a link: at the borrow, for a later version, at a notch. A version
  it blocks, or one whose permission is too small for the link, is not handed over; while it is active the borrower has
  nothing in its place, and the miss error says the lender blocks it. A notch back gives the old version again.
- Taking an index back takes back what the borrower holds of it, also a copy a notch made of a version bound through the
  Book; a version that was kept out isn't asked for back.
- A transfer doesn't check a link it moves again, so it goes through with nothing active. A load leaves out a loan that
  may no longer go, and names it.
- Unchanged: a `whitelist_all` lender hands over everything; taking an index whose active version is blocked is refused
  (outside borrow all); nothing on a warm meld. Borrow all's loans come with the lower permission instead (#565).
- #572: the Book announces a `bind_inactive` to index borrowers itself, so the Book's own call reaches them as the
  Conduit's does.
