import unittest
from unittest.mock import Mock
from gemini import GeminiAssistant

def result(text,finish='STOP'):
    return {'candidates':[{'finishReason':finish,'content':{'parts':[{'text':text}]}}]}

class AnswerLimitTests(unittest.TestCase):
    def test_plain_text_is_accepted(self):
        a=GeminiAssistant('test');a.fetch=Mock(return_value=result('可以協助規劃旅遊。'))
        self.assertEqual(a.answer('旅行建議',[],{})['answer'],'可以協助規劃旅遊。')
    def test_truncated_answer_retries_once(self):
        a=GeminiAssistant('test');a.fetch=Mock(side_effect=[result('未完成','MAX_TOKENS'),result('完整摘要')])
        r=a.answer('摩洛哥旅遊攻略',[],{})
        self.assertEqual(r['answer'],'完整摘要');self.assertFalse(r['incomplete']);self.assertEqual(a.fetch.call_count,2)
    def test_repeated_limit_is_labelled_not_hidden(self):
        a=GeminiAssistant('test');a.fetch=Mock(return_value=result('部分攻略','MAX_TOKENS'))
        r=a.answer('旅行建議',[],{})
        self.assertTrue(r['incomplete']);self.assertIn('部分內容',r['answer']);self.assertEqual(a.fetch.call_count,2)
    def test_empty_reasoning_only_completion_can_retry(self):
        a=GeminiAssistant('test');a.fetch=Mock(side_effect=[result('','MAX_TOKENS'),result('完整摘要')])
        self.assertEqual(a.answer('旅行建議',[],{})['answer'],'完整摘要')

if __name__=='__main__':unittest.main()
