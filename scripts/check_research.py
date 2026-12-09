from backend.services.final_research_service import correlations,areas,events,validation
c=correlations(); a=areas(); e=events()
assert len(c)==20 and len(a)==192
assert all(r['r'] is None or -1<=r['r']<=1 for r in c)
assert all(r['q'] is None or 0<=r['q']<=1 for r in c)
print('CORRELATIONS:',len(c),'MONTHS:',len(a),'CANDIDATE_EVENTS:',len(e),'VALIDATION:',validation()['status'])
