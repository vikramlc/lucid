import unittest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from lucid_api.content import clean_url
from lucid_api.db import Base, Workspace, Document, Passage
from lucid_api.worker import score, choose, validate_lesson

class LocalCoreTests(unittest.TestCase):
    def test_source_allowlist_blocks_local_and_unsafe_urls(self):
        for url in ['http://stripe.com/blog/idempotency','https://localhost/private','https://127.0.0.1/','https://stripe.com.evil.example/','https://user@stripe.com/blog','https://stripe.com:8443/blog','file:///etc/passwd']:
            with self.subTest(url=url),self.assertRaises(ValueError):clean_url(url)
        self.assertEqual(clean_url('https://stripe.com/blog/idempotency?tracking=1'),'https://stripe.com/blog/idempotency')
        self.assertEqual(clean_url('https://redis.io/docs/latest/develop/data-types/'),'https://redis.io/docs/latest/develop/data-types/')
    def test_reliability_goal_ranks_relevant_engineering_sources(self):
        w=Workspace(goal='Build reliable APIs with retries',role='Backend engineer',context='Python')
        stripe=Document(title='Designing robust APIs with idempotency',canonical_url='https://stripe.com/blog/idempotency',publisher='Stripe Engineering',passages=[])
        unrelated=Document(title='Image generation survey',canonical_url='https://arxiv.org/abs/123',publisher='Research',passages=[])
        self.assertGreater(score(w,stripe),score(w,unrelated))
    def test_source_passages_affect_matching(self):
        w=Workspace(goal='Pipeline data ingestion',context='')
        d=Document(title='A systems article',canonical_url='https://stripe.com/anything',publisher='Source',passages=[Passage(position=0,heading='Data ingestion',body='A pipeline can replay inputs.',anchor='')])
        self.assertGreater(score(w,d),0)
    def test_goal_topic_outweighs_stack_context(self):
        w=Workspace(goal='Learn about Redis',role='Backend engineer',context='Java Spring Boot Kafka PostgreSQL')
        redis=Document(title='Redis data types',canonical_url='https://redis.io/docs/latest/develop/data-types/',publisher='Redis',passages=[])
        java=Document(title='Java application design',canonical_url='https://example.test/java',publisher='Archive',passages=[])
        self.assertGreater(score(w,redis),score(w,java))
    def test_weak_keyword_overlap_is_not_presented_as_recommendation(self):
        engine=create_engine('sqlite:///:memory:')
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            w=Workspace(goal='Study medieval music notation',role='Music teacher',context='Manuscripts')
            db.add_all([w,Document(title='NVIDIA game physics',canonical_url='https://example.test/physics',publisher='Archive',status='available',passages=[Passage(position=0,heading='Experiments',body='Researchers study simulations.',anchor='')]),Document(title='GitHub push processing',canonical_url='https://example.test/push',publisher='GitHub',status='available',passages=[Passage(position=0,heading='Event pipeline',body='Push events are processed reliably.',anchor='')])]);db.commit()
            self.assertEqual(choose(db,w),[])
    def test_full_lesson_rejects_short_or_uncited_output(self):
        body={'headline':'A concrete lesson about Redis caching','dek':'A practical guide to the cache path',
              'concept':'A'*600,'mechanism':'B'*600,'worked_example':'C'*600,
              'implementation_steps':['Configure the application with a real cache manager.']*3,
              'verification_steps':['Check whether the second call avoids the database.']*2,
              'limitations':['Understand that stale cached values can persist.']*2,
              'quiz':{'question':'What happens when the cached key already exists?','answer':'The stored value is returned without invoking the method.'},
              'claims':[{'claim':'The cache can reuse a previous result.','passage_id':'source-1','caveat':'Only when the cache key matches the method call.'}]*2}
        validate_lesson(body,{'source-1'})
        body['mechanism']='Too short'
        with self.assertRaises(ValueError):validate_lesson(body,{'source-1'})
        body['mechanism']='B'*300
        body['claims'][0]['passage_id']='made-up-id'
        with self.assertRaises(ValueError):validate_lesson(body,{'source-1'})
        body['claims'][0]['passage_id']='source-1'
        body['worked_example']+=' This improves throughput by 90%.'
        with self.assertRaises(ValueError):validate_lesson(body,{'source-1'},'Source mentions no performance figure.')
        body['worked_example']='C'*600
        body['verification_steps'][0]='Run `KEYS *` to inspect every cache entry in the server.'
        with self.assertRaises(ValueError):validate_lesson(body,{'source-1'},'Source mentions cache entries but no command.')

if __name__=='__main__':unittest.main()
