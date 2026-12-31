import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from sc1.campaign import talent_balance as balance
from sc1.campaign import build_rework_catalog as builder, generate_native_catalog, effect_copy
from sc1.campaign.runtime_catalog import load_catalog
from sc1.native_campaign.build_native_runtime import catalog_inputs

class TalentBalanceTests(unittest.TestCase):
    def test_carrier_legend_focus_ramp(self):
        item=load_catalog(expected_version=2)['talents'][238+148]
        self.assertEqual(item['id'],'e021408c-a180-5275-9f8b-1792e28b2524')
        self.assertEqual(item['effect']['focus_limit'],240)
        self.assertIn('최대 +240%',item['description'])
        self.assertEqual(item['effect']['focus_step_percent'],20)
        self.assertIn('캐리어의 인터셉터',item['description'])

    def test_wire_and_frozen_mechanics_remain_recoverable(self):
        current=load_catalog(expected_version=2);old=load_catalog()
        self.assertEqual([balance.historical(x) for x in current['talents'][:238]],old['talents'])
        self.assertEqual(current['curses'][:15],old['curses'])
        for item in current['talents']:
            self.assertEqual(item['effect']['benefit_power_quarters'],balance.power_quarters(item))
            before=balance.historical(item)
            for key in ('id','bit_index','rank_slot','repeatable','source_description','missions'):
                self.assertEqual(item.get(key),before.get(key))

    def test_complete_rebuild_matches_catalog_contract_and_native_tables(self):
        # Run the full production pipeline from its editable inputs. Never
        # overwrite any pinned file or use a shipping JSON as the new output.
        current=load_catalog(expected_version=2)
        original=builder.ROOT
        contract=json.loads(builder.CONTRACT.read_text(encoding='utf8'))
        includes=Path('sc1/native_campaign/plugin/include')
        with TemporaryDirectory() as directory:
            root=Path(directory)
            for source in (builder.SOURCE,builder.SOURCE.with_name('display_copy.json'),
                           original/includes/'rework_wave_policy.h'):
                destination=root/source.relative_to(original)
                destination.parent.mkdir(exist_ok=True,parents=True)
                shutil.copyfile(source,destination)
            with patch.multiple(builder,ROOT=root,SOURCE=root/builder.SOURCE.relative_to(original),
                                TARGET=root/builder.TARGET.name,CONTRACT=root/builder.CONTRACT.name),\
                 patch.object(generate_native_catalog,'ROOT',root):
                rebuilt=builder.build(coverage=current['native_coverage'])
                generate_native_catalog.generate(rebuilt)
                self.assertEqual(current,rebuilt)
                self.assertEqual(current,json.loads(builder.TARGET.read_text(encoding='utf8')))
                self.assertEqual(contract,json.loads(builder.CONTRACT.read_text(encoding='utf8')))
            headers=list((root/includes).glob('*.generated.h'))
            self.assertEqual(len(headers),9)
            for header in headers:
                self.assertEqual((original/includes/header.name).read_text(encoding='utf8'),
                                 header.read_text(encoding='utf8'),header.name)

    def test_qualitative_effects_have_concrete_bonus_display(self):
        current=load_catalog(expected_version=2)
        qualitative=(19,46,47,54,60,63,65,85,87,90,92,93,94,97,98,100,102,103,106,116,132,133,134,135,136,142)
        updates={54:'정지 시 2배·이동 중 3배',63:'지속 최대 2배',65:'매 4번째에 무료 야마토',
                 90:'30%씩 최대 180%',92:'원래 공격의70%',94:'5초간 이동 속도 -50%',
                 97:'지상 공격과 공격 간격을 공유',98:'재사용 약 3.2초',100:'공중 적 최대 5기',
                 102:'체력 피해가 2배',106:'지상 피해200%, 공중 피해200%',135:'5초간 이동 속도 -50%',
                 136:'2.25배',142:'피해 +200% 추가'}
        for ordinal in qualitative:
            item=current['talents'][238+ordinal]
            if ordinal!=85:self.assertNotEqual(item['description'],item['pre_balance_description'],ordinal)
            if ordinal==103:
                self.assertIn('초당 최대 체력 3%',item['description'])
                self.assertEqual(item['effect']['swarm_max_hp_regen_percent_per_second'],3)
            elif ordinal in (60,85):
                self.assertTrue(item['effect']['retired'])
                self.assertIn('삭제된 재능',item['description'])
            elif ordinal in updates:self.assertIn(updates[ordinal],item['description'],ordinal)
            else:self.assertEqual(item['description'],effect_copy.with_subject(item,balance.DESCRIPTIONS[ordinal]))
        for item in current['talents'][:238]:
            if item['effect']['type']=='multi_target':self.assertIn('+25%',item['description'])

    def test_native_power_table_and_catalog_pins_match(self):
        contract,pins=catalog_inputs();self.assertEqual(contract['implemented_talents'],562);self.assertEqual(len(pins),3)

    def test_economic_descriptions_and_powers_match_the_november_refresh(self):
        current=load_catalog(expected_version=2)
        economy=[x for x in current['talents'] if x.get('category')=='economy']
        self.assertEqual(len(economy),24)
        ammo=current['talents'][355]
        self.assertEqual(ammo['category'],'combat')
        self.assertEqual(balance.power_quarters(ammo),4)
        for item in economy:
            self.assertEqual(balance.power_quarters(item),4)
            ordinal=item.get('effect_ordinal')
            changes={2:'일꾼 2기가 동시에 채취',4:'생산·건설 시간이 3초',7:'일꾼 4기 지원',23:'삭제된 재능',25:'항상 25%'}
            if ordinal in changes:self.assertIn(changes[ordinal],item['description'])
            elif ordinal in (5,153,157,160):self.assertEqual(item['description'],effect_copy.with_subject(item,balance.DESCRIPTIONS[ordinal]))
            else:self.assertEqual(item['description'],effect_copy.with_subject(item,item['pre_balance_description']))
        for bit in (15,56,65,79,84):
            self.assertEqual(balance.power_quarters(current['talents'][bit]),4)
