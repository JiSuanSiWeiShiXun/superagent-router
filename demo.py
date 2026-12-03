"""Two read-only turns over fictional records. Run with Python 3.10 or later."""
import argparse
import json

if __package__:
    from .agent import Evidence, answer
else:
    from agent import Evidence, answer


DESIGN = '10000000-0000-4000-a000-000000000001'
PREVIEW = '10000000-0000-4000-a000-000000000002'
TASKS = {DESIGN: '设计搜索页', PREVIEW: '交付搜索预览'}
RUN = 7


def read_task(task):
    return {'title': TASKS[task], 'status': 'In progress'}


def read_work(request):
    if request == {'name': 'status', 'task': PREVIEW}:
        return {'runs': [{'run': RUN, 'state': 'done'}], 'worker_online': True, 'next_before': None}
    if request == {'name': 'why', 'task': PREVIEW, 'run': RUN}:
        return {'state': 'done', 'reviews': [
            {'digest': '123abcde' * 8, 'preview': 'https://example.org/preview',
             'goal_version': 2, 'card': 9, 'decision': '本人已退回'}]}
    raise ValueError('这份示例没有对应的工单')


def recorded_turns():
    """Replay sample model choices. The real Router executes and checks each one."""
    ref = {'task': PREVIEW, 'run': RUN}
    calls = iter([('list_tasks', {}), ('status', {'task': PREVIEW}), ('why', ref),
                  ('present', {'items': [{'task': DESIGN}, ref]}),
                  ('list_tasks', {}), ('why', ref), ('present', {'items': [ref]})])

    def turn(messages, tools, system, *, timeout):
        name, args = next(calls)
        return {'stop_reason': 'tool_use', 'content': [
            {'type': 'tool_use', 'name': name, 'input': args, 'id': f'call-{len(messages)}'}]}
    return turn


def live_turns(model):
    from anthropic import Anthropic

    client = Anthropic()

    def turn(messages, tools, system, *, timeout):
        response = client.messages.create(model=model, max_tokens=1024, messages=messages,
                                          tools=tools, system=system, timeout=timeout)
        return response.model_dump(exclude_none=True)
    return turn


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', help='调用此 Anthropic Messages 模型，让模型自主选工具')
    args = parser.parse_args()
    model_turn = live_turns(args.model) if args.model else recorded_turns()
    print('真实模型 · 合成数据' if args.model else '离线回放 · 合成数据与预录的模型选择')
    previous = []
    for question in ['哪些任务在做，哪些工作有交付？', '第二项我验收过吗？']:
        evidence = Evidence(TASKS, {PREVIEW}, previous, read_task, read_work)
        reply, previous = answer(question, evidence, model_turn)
        print(question, reply, json.dumps(evidence.audit, ensure_ascii=False), sep='\n')


if __name__ == '__main__':
    main()
