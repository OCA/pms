To use this module, please, read the complete user guide at `<roomdoo.com>`_.

Working with derived room type prices
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The price of a room type is only derived from its base room type on the days
a pricelist has no rule of its own for it, whatever the generic rules of the
pricelist say:

* An item of the derived room type in the pricelist sets its price on its
  dates: it overrides the derivation there, and the room type follows its base
  again once the item is removed.
* Rules on a product category or on all products do not count for a room type
  deriving its price in the pricelist: they keep pricing the other products,
  and the room type is derived from its base room type on the days it has no
  item of its own.
* The base room type is priced by the same pricelist, with its own rules or
  derived in turn. With no rule at all, its sales price is the base.
* Pricelists based on another one through category or global rules (e.g. a
  channel rate 10% above the standard one) apply on top of the derived price,
  as long as the room type does not derive its price in them: set *Derive in
  Pricelists* to the standard pricelist. In a pricelist the room type derives
  in, the room type is derived from the price of its base room type there and
  those rules do not apply to it. The same goes for pricelists holding rules
  for the base room type only, which may not be what you want (e.g. a breakfast
  surcharge per guest of the base room type): give those pricelists rules for
  the derived room types too, or leave them out of *Derive in Pricelists*.
* The base price is computed for the date and the property of the stay only,
  not for the guests: modules pricing by occupancy apply their rules to the
  derived room type afterwards.
* Prices already set on reservations do not follow later changes of the base
  price: use *Update prices* on the reservation to recompute them.
* Massive changes on pricelists leave the derived room types out of the price
  changes when no room type is selected, so that they keep following their
  base, except on the dates they have a price of their own, which is kept.
  Select them explicitly to give them a price of their own.
