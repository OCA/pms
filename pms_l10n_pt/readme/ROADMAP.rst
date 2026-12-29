* Move the generic part of the bulletins (states, queue, retries and
  corrections) to a base module shared with other countries.
* Monthly report for the Portuguese statistics institute (INE).
* Municipal tourist tax and its monthly report.
* Map the territories that SIBA does not know to their sovereign country.
  Today the bulletin is rejected with the SIBA message.
* The check-in rules assume the property does not also apply the Spanish
  ones: with ``pms_l10n_es`` installed, its rules still apply to every
  property.
* SIBA does not report which bulletins of a file were saved when one of
  them is wrong, so every file carries a single bulletin.
* Public holidays are not taken into account in the legal term.
