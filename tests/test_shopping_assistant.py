import copy
import os
import unittest
from unittest.mock import patch
from urllib.error import URLError
from app import app
from customer_chat import answer, signer, workflow_answer
from shopping_assistant import amount,respond

def product(i,price=300000,ram=16,brand='MSI',stock=3,custom=False):
    return dict(id=str(i),slug='equipo-'+str(i),name=brand+' Katana '+str(i),brand=brand,
        category='Laptops',price=price,stock=stock,image='/static/pc.webp',originalPrice=price+50000,
        description='Descripción vigente '+str(i),configurationType='custom' if custom else 'official',
        specs={'Procesador':'Intel Core i7-14650HX','Memoria RAM':str(ram)+' GB RAM','Gráficos':'RTX 5060 8 GB','Sistema operativo':'Windows 11 Home'})

class ShoppingAssistantTests(unittest.TestCase):
    def setUp(self):self.rows=[product(1),product(2,350000,32),product(3,500000,32),product(4,200000,16,stock=0),product(5,250000,32,'ASUS')]
    def reply(self,message,context=None,**kw):return respond(message,lambda:self.rows,context,**kw)

    def test_gemini_receives_only_filtered_live_offers(self):
        self.rows[1]['originalPrice'] = self.rows[1]['price']
        with patch('shopping_assistant.gemini_pick', return_value=0) as choose:
            result = self.reply('Ofertas de laptop MSI para clases hasta S/ 4000')
        cards, uses, _ = choose.call_args.args
        self.assertEqual([card['id'] for card in cards], ['1'])
        self.assertEqual(uses, ['estudio'])
        self.assertEqual(result['products'], cards)
        self.assertEqual(result['catalogAdvisor'], 'gemini')

    def test_general_offers_and_stock_without_ai(self):
        with patch('shopping_assistant.gemini_pick', return_value=None):
            offers = self.reply('¿Qué ofertas hay?')
        available = self.reply('¿Qué hay en existencias?')
        self.assertEqual(offers['intent'], 'recommend')
        self.assertTrue(all(p['stock'] > 0 and p['discount'] > 0 for p in offers['products']))
        self.assertEqual(available['matches'], 4)

    def test_budget_formats_keep_exact_currency_values(self):
        for text,cents in [('4,000',400000),('4.000',400000),('4.000,50',400050),('4,000.50',400050),('4.5k',450000),('4 mil',400000)]:
            self.assertEqual(amount(text),cents,text)
        result=self.reply('Laptop MSI entre S/ 3000 y 4000')
        self.assertEqual([p['id'] for p in result['products']],['1','2'])

    def test_preferences_survive_followups_and_use_live_catalog(self):
        first=self.reply('Una laptop MSI hasta S/ 4,000')
        second=self.reply('Con 32 GB de RAM',first['context'])
        self.assertEqual([p['id'] for p in second['products']],['2'])
        self.rows[1]['stock']=0
        third=self.reply('Mostrar opciones',second['context'])
        self.assertEqual(third['products'],[])
        self.assertEqual(third['context']['filters']['max_price'],400000)
        self.assertEqual(third['context']['filters']['brand'],'msi')

    def test_guided_search_handles_short_budget_answer(self):
        first=self.reply('Hola');self.assertEqual(first['intent'],'guide')
        second=self.reply('Una laptop MSI',first['context']);self.assertEqual(second['context']['awaiting'],'budget')
        third=self.reply('4000',second['context']);self.assertTrue(third['products'])
        self.assertTrue(all(p['price']<=400000 for p in third['products']))

    def test_pagination_is_deterministic_without_duplicate_options(self):
        self.rows=[product(i,200000+i*1000) for i in range(10)]
        first=self.reply('Laptop MSI hasta 4000');second=self.reply('Más opciones',first['context'])
        self.assertEqual(len(first['products']),4);self.assertEqual(len(second['products']),4)
        self.assertFalse(set(first['context']['last_ids'])&set(second['context']['last_ids']))

    def test_comparison_uses_requested_ordinals_and_does_not_invent_specs(self):
        first=self.reply('Laptop hasta 6000')
        result=self.reply('Compara la primera y la tercera',first['context'])
        self.assertEqual([p['id'] for p in result['comparison']['products']],[first['products'][0]['id'],first['products'][2]['id']])
        missing=next(r for r in result['comparison']['rows'] if r['label']=='Pantalla / monitor')
        self.assertEqual(missing['values'],['No especificado en catálogo']*2)

    def test_quote_recalculates_prices_and_quantities_without_mutating_catalog(self):
        before=copy.deepcopy(self.rows)
        result=self.reply('',requested_action='cart',cart_items=[{'id':'1','quantity':2},{'id':'2','quantity':1}])
        self.assertEqual(result['quote']['total'],950000)
        self.assertTrue(result['quote']['fromCart'])
        self.assertTrue(result['quote']['whatsapp'].startswith('https://wa.me/51950407244?'))
        self.assertEqual(self.rows,before)
        self.rows[0]['price']=310000
        result=self.reply('',requested_action='quote',product_ids=['1'])
        self.assertEqual(result['quote']['total'],310000)

    def test_empty_cart_and_out_of_stock_are_explained(self):
        self.assertIn('vacío',self.reply('',requested_action='cart')['reply'])
        result=self.reply('',requested_action='cart',cart_items=[{'id':'4','quantity':2}])
        self.assertEqual(len(result['quote']['warnings']),1)

    def test_no_automatic_relaxation_of_budget_or_brand(self):
        result=self.reply('Laptop MSI hasta 1000')
        self.assertEqual(result['products'],[])
        self.assertEqual(result['context']['filters']['max_price'],100000)
        self.assertEqual(result['context']['filters']['brand'],'msi')

    def test_n8n_outage_keeps_read_only_assistance_available(self):
        with app.test_request_context(),patch.dict(os.environ,{'N8N_WEBHOOK_URL':'http://n8n:5678/webhook/rocsur-chat','CHATBOT_WEBHOOK_SECRET':'w'*48,'CHATBOT_TOOL_SECRET':'t'*48}),patch('customer_chat.urlopen',side_effect=URLError('offline')),patch('customer_chat.all_products',return_value=self.rows):
            result=workflow_answer({'message':'Laptop MSI hasta 4000','customer_id':None})
        self.assertTrue(result['products']);self.assertEqual(result['transport'],'local')

    def test_signed_context_cannot_be_overridden_by_workflow_input(self):
        with patch.dict(os.environ,{'CHATBOT_TOOL_SECRET':'t'*48}),app.test_request_context():
            capability=signer().dumps({'message':'Con 32 GB RAM','customer_id':None,'context':{'filters':{'category':'Laptops','brand':'msi','max_price':400000}}})
        with patch.dict(os.environ,{'CHATBOT_TOOL_SECRET':'t'*48}),patch('customer_chat.all_products',return_value=self.rows),app.test_client() as c:
            response=c.post('/api/internal/chat-tools',json={'capability':capability,'context':{'filters':{'max_price':99999999}},'customer_id':'victim'})
        self.assertEqual(response.status_code,200)
        self.assertEqual([p['id'] for p in response.json['products']],['2'])

    def test_malformed_actions_rejected_before_reading_database(self):
        with patch('customer_chat.connect',side_effect=AssertionError('database should not be accessed')),app.test_client() as c:
            with c.session_transaction() as session:session['csrf']='test'
            for payload in [{'action':{}},{'action':'cart','items':[{'id':'1','quantity':True}]},{'action':'quote','productIds':[{'id':'1'}]}]:
                self.assertEqual(c.post('/api/chat',json=payload,headers={'X-CSRF-Token':'test'}).status_code,400)

if __name__=='__main__':unittest.main()
