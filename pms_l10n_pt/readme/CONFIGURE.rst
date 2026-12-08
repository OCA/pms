The property must have Portugal as its country. Its form then shows the
**Portugal** tab:

* **RNET number** of the establishment.
* **Send bulletins to SIBA**: turns the sending on for the property.
* **SIBA environment**: *Test* sends to the SIBA test service with its public
  credentials, whatever is configured; use it only with fictitious guests.
  *Production* uses the NIF, the establishment number and the access key that
  SIBA gives to the establishment, which must be set to the *Web Service*
  sending method in the SIBA portal.
* **Communicate guests from**: only entries and exits from this date are sent.
  Set it to the first day on which the PMS reports instead of the previous
  system: guests already reported are not sent again, and their exit is.
* **Short name in SIBA** and **SIBA contact**, sent with the name, street,
  city, postal code (NNNN-NNN) and phone of the property in the header of
  every file. SIBA updates the record of the establishment with them.

The tab lists what is still missing. Bulletins created while something is
missing wait in *Missing configuration* and are sent as soon as the
configuration is complete.

Document types: the generic national identity document of
``pms_partner_identification`` validates the number as a tax number of its
country. In a database where it should only be used for Spanish documents,
restrict its countries to Spain, so that foreign identity cards use the
*Identity card* type.

The bulletins are sent by ``queue_job`` jobs on the ``root.siba`` channel.
