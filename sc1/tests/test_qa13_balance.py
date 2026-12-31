import unittest
from sc1.campaign.runtime_catalog import load_catalog
from sc1.campaign import talent_balance
from sc1.campaign import effect_copy


class Qa13BalanceTests(unittest.TestCase):
    def test_live_manual_values_and_historical_inputs(self):
        catalog=load_catalog(expected_version=2)
        for n in (11,12):
            item=catalog['talents'][238+n]
            self.assertIn('+0.5',item['description'])
            self.assertEqual(item['effect']['armor_per_rank'],0.5)
        for n in (26,27,28,67,68,69,108,109,110):
            item=catalog['talents'][238+n]
            self.assertIn('+28%',item['description'])
            self.assertIn('+20%',item['pre_balance_description'])
            self.assertEqual(item['effect']['health_percent_per_rank'],28)
            if n>=108:self.assertEqual(item['effect']['shield_percent_per_rank'],28)
            original=talent_balance.historical(item)
            for key in ('id','bit_index','rank_slot','repeatable','max_rank','source_description'):
                self.assertEqual(item.get(key),original.get(key))

    def test_supply_box_reduced_without_rescaling_economy(self):
        catalog=load_catalog(expected_version=2)
        box=catalog['talents'][243]
        self.assertEqual(box['effect']['resources_per_curse'],25)
        self.assertEqual(box['effect']['resource_total_rounding'],'floor')
        self.assertIn('25씩',box['description'])
        self.assertIn('50씩',box['pre_balance_description'])
        self.assertEqual(box['effect']['benefit_power_quarters'],4)
        self.assertFalse(catalog['economy_talents_scaled'])
        # Later economy and synergy revisions changed these cards independently
        # of the supply box. Verify their live contracts as well as older text.
        updates={
            2: ('일꾼 2기',dict(resource_amount_multiplier=3,simultaneous_mineral_workers=2)),
            4: ('보급량 +8',dict(fast_supply_inherits_building_time_discount=True)),
            7: ('일꾼 4기',dict(base_build_time_reduction_percent=50,expansion_workers=4,expansion_grant_limit=3)),
            23: ('삭제된 재능',dict(retired=True,runtime_disabled=True,offer_retired=True)),
            25: ('25%',dict(continuous_production_research_speed_percent=25)),
        }
        for item in catalog['talents']:
            if item.get('category')=='economy' and item.get('effect_ordinal')!=5:
                ordinal=item.get('effect_ordinal')
                if ordinal in updates and item.get('rework_revision')==5:
                    label,fields=updates[ordinal]
                    self.assertIn(label,item['description'])
                    for field,value in fields.items():self.assertEqual(item['effect'][field],value)
                    continue
                description=talent_balance.DESCRIPTIONS[ordinal] if ordinal in (153,157,160) else item['pre_balance_description']
                self.assertEqual(item['description'],effect_copy.with_subject(item,description))
