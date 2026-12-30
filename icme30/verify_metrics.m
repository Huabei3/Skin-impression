function verify_metrics(folder)
t=readtable(fullfile(folder,"images.csv"),TextType="string");
summary=readtable(fullfile(folder,"metrics.xlsx"),TextType="string");
worst=0;
for i=1:height(summary)
 if summary.n(i)==0,continue,end
 g=split(summary.group(i),"/");
 use=isfinite(t.p);
 if g(1)~="combined",use=use & t.Dataset==g(1);end
 if numel(g)>1,use=use & t.race==g(2);end
 assert(nnz(use)==summary.n(i))
 value=metrics(t.(summary.scale(i))(use),t.MOS(use));
 expected=[summary.STRESS(i),summary.CV(i),summary.r(i)];
 assert(isequal(isnan(expected),isnan(value)))
 worst=max([worst abs(expected-value)],[],"omitnan");
end
disp(worst);assert(worst<1e-9)
end
function out = metrics(x,y)
% STRESS (0-100) from 1-6 ratings, CV (%) with k=1 and y as reference (CV_integration.md).
stress = 100*sqrt(max(0,1-sum(x.*y)^2/(sum(x.^2)*sum(y.^2))));
cv = 100*sqrt(mean((x-y).^2))/mean(y);
r = corrcoef(x,y);
out = [stress cv r(1,2)];
end

