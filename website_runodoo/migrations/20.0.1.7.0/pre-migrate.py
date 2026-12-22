def migrate(cr, version):
    """The new home page has none of the old sections these three small views hooked into, and the pricing links now live
    in views/pages.xml. Switch the views off before the new page loads, or their xpaths would stop the upgrade; Odoo
    then removes them itself at the end, because they are no longer in the module's data."""
    cr.execute("""UPDATE ir_ui_view SET active = false
                   WHERE key IN ('website_runodoo.homepage_pricing', 'website_runodoo.ro_nav_pricing',
                                 'website_runodoo.ro_foot_pricing')""")
