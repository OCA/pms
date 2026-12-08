Nothing changes in the check-in: when a foreign guest of a Portuguese
property is checked in, a bulletin is queued for SIBA, and another one when
the guest leaves. The exit is reported sending the entry bulletin again with
the exit date. If the entry has not been sent yet when the guest leaves, a
single bulletin goes with both dates. Portuguese guests (also those with a
second nationality) and day-use reservations are not reported.

The bulletins are in *Reservations > SIBA bulletins*, filtered by those to
review:

* **Rejected**: SIBA, or the validation before sending, found a problem in the
  guest data. The message says what it is. Fix the guest and press *Retry*.
* **Missing configuration**: see the configuration of the property. A wrong
  access key also leaves the bulletin here.
* **Correction needed**: the check-in was undone or the guest data changed
  after the bulletin was sent. SIBA has no way to correct or cancel a
  bulletin through the web service: *Ask SIBA for a correction* opens an email
  to siba@ssi.gov.pt to complete and send, and *Correction requested* clears
  the warning.

The **Overdue** filter shows the bulletins not sent within the legal term of
three working days.

The citizen card number is the document number printed on the card, for
example ``12345678 9 ZZ1``: nine digits, two letters or digits and the check
digit.
