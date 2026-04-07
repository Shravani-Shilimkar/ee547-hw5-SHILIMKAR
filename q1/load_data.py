# import json
# import boto3
# import sys
# import re
# from decimal import Decimal
# from collections import Counter
# from stopwords import STOPWORDS

# def extract_keywords(abstract):
#     words = re.findall(r'\w+', abstract.lower())
#     filtered = [w for w in words if w not in STOPWORDS and len(w) > 2]
#     return [k for k, v in Counter(filtered).most_common(10)]

# def create_table(dynamodb, table_name):
#     try:
#         table = dynamodb.create_table(
#             TableName=table_name,
#             KeySchema=[
#                 {'AttributeName': 'PK', 'KeyType': 'HASH'},
#                 {'AttributeName': 'SK', 'KeyType': 'RANGE'}
#             ],
#             AttributeDefinitions=[
#                 {'AttributeName': 'PK', 'AttributeType': 'S'},
#                 {'AttributeName': 'SK', 'AttributeType': 'S'},
#                 {'AttributeName': 'GSI1PK', 'AttributeType': 'S'},
#                 {'AttributeName': 'GSI1SK', 'AttributeType': 'S'},
#                 {'AttributeName': 'arxiv_id', 'AttributeType': 'S'},
#             ],
#             GlobalSecondaryIndexes=[
#                 {
#                     'IndexName': 'AuthorIndex',
#                     'KeySchema': [
#                         {'AttributeName': 'GSI1PK', 'KeyType': 'HASH'},
#                         {'AttributeName': 'GSI1SK', 'KeyType': 'RANGE'}
#                     ],
#                     'Projection': {'ProjectionType': 'ALL'}
#                 },
#                 {
#                     'IndexName': 'PaperIdIndex',
#                     'KeySchema': [{'AttributeName': 'arxiv_id', 'KeyType': 'HASH'}],
#                     'Projection': {'ProjectionType': 'ALL'}
#                 },
#                 {
#                     'IndexName': 'KeywordIndex',
#                     'KeySchema': [
#                         {'AttributeName': 'GSI1PK', 'KeyType': 'HASH'},
#                         {'AttributeName': 'GSI1SK', 'KeyType': 'RANGE'}
#                     ],
#                     'Projection': {'ProjectionType': 'ALL'}
#                 }
#             ],
#             BillingMode='PAY_PER_REQUEST'
#         )
#         table.meta.client.get_waiter('table_exists').wait(TableName=table_name)
#         return table
#     except dynamodb.meta.client.exceptions.ResourceInUseException:
#         return dynamodb.Table(table_name)

# def main():
#     path, table_name = sys.argv[1], sys.argv[2]
#     region = 'us-west-2'
#     if '--region' in sys.argv: region = sys.argv[sys.argv.index('--region')+1]
    
#     dynamodb = boto3.resource('dynamodb', region_name=region)
#     table = create_table(dynamodb, table_name)

#     with open(path, 'r') as f:
#         papers = json.load(f)

#     total_items = 0
#     with table.batch_writer() as batch:
#         for paper in papers:
#             keywords = extract_keywords(paper['abstract'])
#             base_item = {**paper, 'keywords': keywords}
            
#             # Pattern: Category + Date Range (Main Table)
#             for cat in paper['categories']:
#                 item = base_item.copy()
#                 item['PK'] = f"CATEGORY#{cat}"
#                 item['SK'] = f"{paper['published']}#{paper['arxiv_id']}"
#                 batch.put_item(Item=item); total_items += 1

#             # Pattern: Author (GSI1)
#             for author in paper['authors']:
#                 item = base_item.copy()
#                 item['PK'] = f"AUTH_MAP#{paper['arxiv_id']}#{author}"
#                 item['SK'] = "AUTHOR"
#                 item['GSI1PK'] = f"AUTHOR#{author}"
#                 item['GSI1SK'] = paper['published']
#                 batch.put_item(Item=item); total_items += 1

#             # Pattern: Keyword (GSI1 - Overloaded)
#             for kw in keywords:
#                 item = base_item.copy()
#                 item['PK'] = f"KW_MAP#{paper['arxiv_id']}#{kw}"
#                 item['SK'] = "KEYWORD"
#                 item['GSI1PK'] = f"KEYWORD#{kw}"
#                 item['GSI1SK'] = paper['published']
#                 batch.put_item(Item=item); total_items += 1

#     print(f"Loaded {len(papers)} papers. Created {total_items} items.")

# if __name__ == "__main__":
#     main()



import json
import boto3
import sys
import re
from decimal import Decimal  # NEW: Import Decimal
from collections import Counter
from stopwords import STOPWORDS

def extract_keywords(abstract):
    if not abstract: return []
    words = re.findall(r'\w+', abstract.lower())
    filtered = [w for w in words if w not in STOPWORDS and len(w) > 2]
    return [k for k, v in Counter(filtered).most_common(10)]

def create_table(dynamodb, table_name):
    try:
        table = dynamodb.create_table(
            TableName=table_name,
            KeySchema=[
                {'AttributeName': 'PK', 'KeyType': 'HASH'},
                {'AttributeName': 'SK', 'KeyType': 'RANGE'}
            ],
            AttributeDefinitions=[
                {'AttributeName': 'PK', 'AttributeType': 'S'},
                {'AttributeName': 'SK', 'AttributeType': 'S'},
                {'AttributeName': 'GSI1PK', 'AttributeType': 'S'},
                {'AttributeName': 'GSI1SK', 'AttributeType': 'S'},
                {'AttributeName': 'arxiv_id', 'AttributeType': 'S'},
            ],
            GlobalSecondaryIndexes=[
                {
                    'IndexName': 'AuthorIndex',
                    'KeySchema': [
                        {'AttributeName': 'GSI1PK', 'KeyType': 'HASH'},
                        {'AttributeName': 'GSI1SK', 'KeyType': 'RANGE'}
                    ],
                    'Projection': {'ProjectionType': 'ALL'}
                },
                {
                    'IndexName': 'PaperIdIndex',
                    'KeySchema': [{'AttributeName': 'arxiv_id', 'KeyType': 'HASH'}],
                    'Projection': {'ProjectionType': 'ALL'}
                },
                {
                    'IndexName': 'KeywordIndex',
                    'KeySchema': [
                        {'AttributeName': 'GSI1PK', 'KeyType': 'HASH'},
                        {'AttributeName': 'GSI1SK', 'KeyType': 'RANGE'}
                    ],
                    'Projection': {'ProjectionType': 'ALL'}
                }
            ],
            BillingMode='PAY_PER_REQUEST'
        )
        print(f"Creating table {table_name}...")
        table.meta.client.get_waiter('table_exists').wait(TableName=table_name)
        return table
    except dynamodb.meta.client.exceptions.ResourceInUseException:
        return dynamodb.Table(table_name)

def main():
    if len(sys.argv) < 3:
        print("Usage: python load_data.py <papers_json_path> <table_name> [--region REGION]")
        return

    path, table_name = sys.argv[1], sys.argv[2]
    region = 'us-west-2'
    if '--region' in sys.argv:
        region = sys.argv[sys.argv.index('--region') + 1]
    
    dynamodb = boto3.resource('dynamodb', region_name=region)
    table = create_table(dynamodb, table_name)

    # KEY CHANGE: parse_float=Decimal ensures all numbers work with DynamoDB
    with open(path, 'r') as f:
        papers = json.load(f, parse_float=Decimal)

    total_items = 0
    print(f"Loading {len(papers)} papers into DynamoDB...")
    
    with table.batch_writer() as batch:
        for paper in papers:
            keywords = extract_keywords(paper.get('abstract', ''))
            
            # 1. Main Table Items (Category access)
            for cat in paper.get('categories', []):
                item = paper.copy()
                item['keywords'] = keywords
                item['PK'] = f"CATEGORY#{cat}"
                item['SK'] = f"{paper['published']}#{paper['arxiv_id']}"
                batch.put_item(Item=item)
                total_items += 1

            # 2. Author Items (GSI)
            for author in paper.get('authors', []):
                item = paper.copy()
                item['keywords'] = keywords
                item['PK'] = f"AUTH_MAP#{paper['arxiv_id']}#{author}"
                item['SK'] = "AUTHOR"
                item['GSI1PK'] = f"AUTHOR#{author}"
                item['GSI1SK'] = paper['published']
                batch.put_item(Item=item)
                total_items += 1

            # 3. Keyword Items (GSI)
            for kw in keywords:
                item = paper.copy()
                item['keywords'] = keywords
                item['PK'] = f"KW_MAP#{paper['arxiv_id']}#{kw}"
                item['SK'] = "KEYWORD"
                item['GSI1PK'] = f"KEYWORD#{kw}"
                item['GSI1SK'] = paper['published']
                batch.put_item(Item=item)
                total_items += 1

    print(f"Success! Loaded {len(papers)} papers.")
    print(f"Total DynamoDB items created: {total_items}")
    print(f"Denormalization factor: {total_items/len(papers):.1f}x")

if __name__ == "__main__":
    main()