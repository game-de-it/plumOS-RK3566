"""Validate translations without a device, SDK, network or pairing data."""
from pathlib import Path
import json
import re
import unittest
import dialog

ROOT = Path(__file__).resolve().parent

class Localization(unittest.TestCase):
    def test_matching_keys_and_formats(self):
        def check(source, target, key):
            self.assertIs(type(target),type(source),key)
            if isinstance(source,dict):
                self.assertEqual(source.keys(),target.keys(),key)
                for k,v in source.items():
                    check(v,target[k],key+'.'+k)
            elif isinstance(source,list):
                self.assertEqual(len(source),len(target),key)
                for i,v in enumerate(source):
                    check(v,target[i],f'{key}[{i}]')
            else:
                self.assertTrue(target.strip(),key)
                def fields(text):
                    return sorted(re.findall(r'\\{[^{}]+\\}',text))
                self.assertEqual(fields(source),fields(target),key)
        for name in ('lang','setup-lang'):
            folder=ROOT/name
            self.assertEqual({p.stem for p in folder.glob('*.json')},set(dialog.LANGUAGES))
            master=json.loads((folder/'ja.json').read_text())
            for code in dialog.LANGUAGES:
                check(master,json.loads((folder/(code+'.json')).read_text()),name+'/'+code)

    def test_content_width(self):
        for code in dialog.LANGUAGES:
            t=json.loads((ROOT/'lang'/(code+'.json')).read_text())
            latin=code not in ('ja','ch')
            for key in ('pair','offline','wake_error','wake_request','wake_phone','wake_limit','wake_wait'):
                line=t[key]+(' ' if latin else '　')+'1/6'
                self.assertLessEqual(len(line),dialog.width(line,latin),(code,key,line))
            for key in ('file_saved','saved_empty','audio_playing','audio_stop','media_hint','picture_hint','wall_confirm','wall_keys','wall_saved','wall_connect'):
                self.assertLessEqual(len(t[key]),dialog.width(t[key],latin),(code,key))
            for sound in t['scene_voice']:
                for line in [t['game_keys']+'  '+sound,'10/10  '+t['scene_continue']+'  '+sound]:
                    self.assertLessEqual(len(line),dialog.width(line,latin),(code,line))
            for topic in t['scene_questions']:
                line=t['scene_confirm'].format(topic=topic)
                self.assertLessEqual(len(line),dialog.width(line,latin),(code,line))
            for line in t['scene_more']+[t['scene_send'],t['game_keys'],t['game_return'],
                                        '10/10  '+t['scene_buffer'],'10/10  '+t['scene_continue']]:
                self.assertLessEqual(len(line),dialog.width(line,latin),(code,line))
            for topic in t['guide']:
                line=t['guide_send'].format(topic=topic)
                self.assertLessEqual(len(line),dialog.width(line,latin),(code,line))
            for key in ('guide_keys','guide_retry','desk_keys','desk_stop','desk_only','desk_send','desk_try','desk_quiet'):
                self.assertLessEqual(len(t[key]),dialog.width(t[key],latin),(code,key))
            for line in (t['disconnected']+'  '+t['desk_keys'],
                         t['desk_hours']+'  08:00 - 22:00',
                         t['desk_talk']+'  '+t['desk_minutes'].format(n=30),
                         t['desk_minutes'].format(n=60)+'  /  '+t['desk_hour'],
                         t['desk_hour']+'  '+t['desk_voice']):
                self.assertLessEqual(len(line),dialog.width(line,latin),(code,line))
            for key in ('topic_title','theme_title','settings','saved_title'):
                line=t[key]+(' ' if latin else '　')+'16/16'
                self.assertLessEqual(len(line),dialog.width(line,latin),(code,key,line))
            self.assertEqual(t['options'][6], t['saved_title'])
            self.assertEqual(t['offline_options'][2], t['saved_title'])
            for row in t['options']:
                text=row.format(output=t['auto'],theme=max(t['theme_names'].values(),key=len))
                self.assertLessEqual(len(text),dialog.width(text,latin),(code,text))
            for key in ('unpair','unpair_error'):
                for line in t[key].splitlines():
                    self.assertLessEqual(len(line),dialog.width(line,latin),(code,line))
            for key in ('theme_names',):
                for text in t[key].values():
                    name=text+t['theme_saved']
                    self.assertLessEqual(len(name),27 if latin else 20,(code,name))
            self.assertEqual(dialog.suggestions(json.dumps(t['fallback'])),t['fallback'])

if __name__ == '__main__':
    unittest.main()
