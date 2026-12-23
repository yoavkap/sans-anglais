from fontTools.ttLib.tables import otTables as ot


def nested_calls(lookup):
    todo = list(lookup.SubTable)
    while todo:
        item = todo.pop()
        if isinstance(item, ot.SubstLookupRecord):
            yield item
        elif isinstance(item, (list, tuple)):
            todo += item
        elif hasattr(item, "__dict__") and not isinstance(item, (ot.Coverage, ot.ClassDef)):
            todo += vars(item).values()


def install(font, lookups, feature, active):
    table = font["GSUB"].table
    shift = len(lookups)
    for lookup in table.LookupList.Lookup:
        for call in nested_calls(lookup):
            call.LookupListIndex += shift
    table.LookupList.Lookup = [*lookups, *table.LookupList.Lookup]
    table.LookupList.LookupCount = len(table.LookupList.Lookup)

    records = table.FeatureList.FeatureRecord
    for record in records:
        record.Feature.LookupListIndex = [i + shift for i in record.Feature.LookupListIndex]
    added = ot.FeatureRecord()
    added.FeatureTag, added.Feature = feature, ot.Feature()
    added.Feature.FeatureParams = None
    added.Feature.LookupListIndex, added.Feature.LookupCount = active, len(active)

    everything = [*records, added]
    order = sorted(range(len(everything)), key=lambda i: everything[i].FeatureTag)
    place = {old: new for new, old in enumerate(order)}
    table.FeatureList.FeatureRecord = [everything[i] for i in order]
    table.FeatureList.FeatureCount = len(order)
    for script in (r.Script for r in table.ScriptList.ScriptRecord):
        for language in filter(None, [script.DefaultLangSys, *(r.LangSys for r in script.LangSysRecord)]):
            language.FeatureIndex = sorted(place[i] for i in [*language.FeatureIndex, len(records)])
            language.FeatureCount = len(language.FeatureIndex)
            if language.ReqFeatureIndex != 0xFFFF:
                language.ReqFeatureIndex = place[language.ReqFeatureIndex]
