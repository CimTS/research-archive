; benchmark generated from python API
(set-info :status unknown)
(declare-fun post_row () (_ BitVec 32))
(declare-fun actual_block_x () (_ BitVec 32))
(declare-fun workitem_x () (_ BitVec 32))
(declare-fun k0 () (_ BitVec 32))
(declare-fun k00 () (_ BitVec 32))
(assert
 (= (bvand post_row (_ bv127 32)) (_ bv0 32)))
(assert
 (bvult workitem_x actual_block_x))
(assert
 (bvule actual_block_x (_ bv1024 32)))
(assert
 (or (= k0 (_ bv0 32)) (= k0 (_ bv32 32))))
(assert
 (or (= k00 (_ bv0 32)) (= k00 (_ bv64 32))))
(assert
 (let ((?x86 ((_ sign_extend 32) (bvadd (bvadd post_row k00) (bvand (bvadd k0 workitem_x) (_ bv4294967264 32))))))
(let ((?x89 (bvadd ?x86 ((_ sign_extend 32) (bvand (bvadd k0 workitem_x) (_ bv31 32))))))
(let ((?x28 ((_ sign_extend 32) (bvadd (bvadd post_row k00) (bvadd k0 workitem_x)))))
(and (distinct ?x28 ?x89) true)))))
(check-sat)
