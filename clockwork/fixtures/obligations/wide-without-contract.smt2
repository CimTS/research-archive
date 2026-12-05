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
 (let ((?x25 (bvadd k0 workitem_x)))
(let ((?x38 ((_ sign_extend 32) ?x25)))
(let ((?x37 (bvadd ((_ sign_extend 32) post_row) ((_ sign_extend 32) k00))))
(let ((?x39 (bvadd ?x37 ?x38)))
(let ((?x28 ((_ sign_extend 32) (bvadd (bvadd post_row k00) ?x25))))
(and (distinct ?x28 ?x39) true)))))))
(check-sat)
