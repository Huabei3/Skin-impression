function export_named(root,out)
rows={};
for d=dir(fullfile(root,'*','*','*','ellipPara','fitRes.mat'))'
 f=fullfile(d.folder,d.name);
 if isempty(regexp(f,'[fm]\d\d[ir][\\/](non_model|model_group)[\\/]\d\d','once')), continue,end
 if contains(f,'model_group')~=contains(f,'07Fidelity'), continue,end
 a=load(f,'picname_check','par_all');
 names=string(vertcat(a.picname_check{:}));
 n=size(a.par_all,1); parts=split(string(f),filesep); id=parts(end-4); assert(numel(names)>=n && all(startsWith(names(1:n),id)) && ~any(startsWith(names(n+1:end),id))); if numel(names)>n,disp(f);disp(names(n+1:end));end; names=names(1:n); assert(numel(unique(names))==n)
 del=fullfile(d.folder,'delete_log','row_delete_data.mat');
 for i=1:numel(names)
  rows(end+1,:)={f,char(names(i)),i,a.par_all(i,4),a.par_all(i,5),isfile(del)};
 end
end
writecell([{'fit','scene','row','a','b','delete_log'};rows],out)
disp(rows(1,:))
end
